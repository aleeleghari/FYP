"""
Authentication and Authorization module
Handles user login, token generation, and role-based access control
"""

import json
import os
from datetime import datetime, timedelta, timezone
import jwt
import uuid
from functools import wraps
from flask import request, jsonify
from werkzeug.security import check_password_hash, generate_password_hash

# Configuration — resolve data files relative to this module, not the working
# directory, so the dashboard can be started from anywhere. With a bare relative
# path, launching Flask from another folder made load_users() silently return an
# empty list and every login fail with "Invalid credentials".
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.environ.get('USERS_FILE', os.path.join(BASE_DIR, 'users.json'))
LOGS_FILE = os.environ.get('ACTIVITY_LOGS_FILE', os.path.join(BASE_DIR, 'activity_logs.json'))
SECRET_KEY = os.environ.get('BDD_SECRET_KEY', 'bdd-testing-secret-key-2026-secure!!')
TOKEN_EXPIRATION_HOURS = 24
MAX_ACTIVITY_LOGS = 1000


class AuthManager:
    """Manages authentication and authorization"""

    @staticmethod
    def _is_hashed_password(value):
        """Return True when a stored password is already hashed."""
        if not isinstance(value, str):
            return False
        return value.startswith(('scrypt:', 'pbkdf2:', 'sha256:', 'bcrypt:', 'argon2:', 'md5:'))

    @staticmethod
    def _normalize_users(users_data):
        """Ensure stored credentials are hashed while preserving compatibility."""
        if not isinstance(users_data, dict):
            return {'users': [], 'sessions': []}
        for user in users_data.get('users', []):
            stored_password = user.get('password')
            if not isinstance(stored_password, str):
                continue
            if not AuthManager._is_hashed_password(stored_password):
                user['password'] = generate_password_hash(stored_password)
        return users_data
    
    @staticmethod
    def load_users():
        """Load users from JSON file"""
        if os.path.exists(USERS_FILE):
            try:
                # utf-8-sig: tolerate a BOM (Windows editors add one). With plain
                # utf-8 a BOM made the file "unreadable", so no users loaded and
                # every login failed.
                with open(USERS_FILE, 'r', encoding='utf-8-sig') as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    return {'users': [], 'sessions': []}
                return AuthManager._normalize_users(data)
            except (json.JSONDecodeError, OSError) as e:
                print(f"Warning: could not read {USERS_FILE}: {e}")
        return {'users': [], 'sessions': []}
    
    @staticmethod
    def save_users(data):
        """Save users to JSON file"""
        payload = AuthManager._normalize_users(data)
        with open(USERS_FILE, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2)
    
    @staticmethod
    def load_logs():
        """Load activity logs from JSON file (tolerant of corruption)."""
        if not os.path.exists(LOGS_FILE):
            return {'logs': []}
        try:
            # utf-8-sig: a BOM otherwise fails to parse and the whole log is
            # moved aside to .broken.
            with open(LOGS_FILE, 'r', encoding='utf-8-sig') as f:
                raw = f.read()
            if not raw.strip():
                return {'logs': []}
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                # Recover trailing garbage / concatenated JSON objects
                data, _ = json.JSONDecoder().raw_decode(raw)
            if not isinstance(data, dict):
                return {'logs': []}
            logs = data.get('logs', [])
            if not isinstance(logs, list):
                logs = []
            return {'logs': logs}
        except (OSError, json.JSONDecodeError, ValueError) as e:
            print(f"Warning: could not read {LOGS_FILE}: {e}")
            # Back up broken file once
            try:
                broken = LOGS_FILE + '.broken'
                if os.path.exists(LOGS_FILE) and not os.path.exists(broken):
                    os.replace(LOGS_FILE, broken)
            except OSError:
                pass
            return {'logs': []}
    
    @staticmethod
    def save_logs(data):
        """Save activity logs to JSON file (atomic write, capped size)."""
        logs = list(data.get('logs', []))
        if len(logs) > MAX_ACTIVITY_LOGS:
            logs = logs[-MAX_ACTIVITY_LOGS:]
        payload = {'logs': logs}
        tmp_path = LOGS_FILE + '.tmp'
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, LOGS_FILE)
    
    @staticmethod
    def _matches_password(stored_password, submitted_password):
        """Verify a submitted password against a stored value.

        Accepts legacy plain-text values during migration and automatically
        rehashes them on successful login.
        """
        if not stored_password or not submitted_password:
            return False
        if AuthManager._is_hashed_password(stored_password):
            try:
                return check_password_hash(stored_password, submitted_password)
            except ValueError:
                return False
        return stored_password == submitted_password

    @staticmethod
    def authenticate(username, password):
        """Authenticate user and return token"""
        users_data = AuthManager.load_users()
        
        user = None
        for u in users_data.get('users', []):
            if u.get('username') != username:
                continue
            if AuthManager._matches_password(u.get('password'), password):
                user = u
                break
        
        if not user:
            return None, 'Invalid credentials'
        
        if not user.get('active', True):
            return None, 'User account is inactive'

        stored_password = user.get('password')
        if stored_password and not AuthManager._is_hashed_password(stored_password):
            user['password'] = generate_password_hash(password)
            AuthManager.save_users(users_data)
        
        # Generate token
        token_data = {
            'user_id': user['id'],
            'username': user['username'],
            'role': user['role'],
            'exp': datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRATION_HOURS),
            'iat': datetime.now(timezone.utc)
        }
        
        token = jwt.encode(token_data, SECRET_KEY, algorithm='HS256')
        
        # Update last login
        user['last_login'] = datetime.now().isoformat()
        AuthManager.save_users(users_data)
        
        # Log activity
        AuthManager.log_activity(user['id'], user['username'], 'LOGIN', 'User logged in')
        
        return token, None
    
    @staticmethod
    def verify_token(token):
        """Verify JWT token"""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
            return payload, None
        except jwt.ExpiredSignatureError:
            return None, 'Token has expired'
        except jwt.InvalidTokenError:
            return None, 'Invalid token'
    
    @staticmethod
    def log_activity(user_id, username, action, details):
        """Log user activity (never raises — auth must stay available)."""
        try:
            logs_data = AuthManager.load_logs()
            log_entry = {
                'id': str(uuid.uuid4()),
                'user_id': user_id,
                'username': username,
                'action': action,
                'details': details,
                'timestamp': datetime.now().isoformat(),
                'ip_address': request.remote_addr if request else 'Unknown'
            }
            logs_data.setdefault('logs', []).append(log_entry)
            AuthManager.save_logs(logs_data)
        except Exception as e:
            print(f"Warning: activity log write failed: {e}")
    
    @staticmethod
    def get_user_by_id(user_id):
        """Get user by ID"""
        users_data = AuthManager.load_users()
        for user in users_data.get('users', []):
            if user['id'] == user_id:
                return user
        return None
    
    @staticmethod
    def add_user(username, password, email, role='user'):
        """Add new user"""
        users_data = AuthManager.load_users()
        
        # Check if user exists
        for u in users_data.get('users', []):
            if u['username'] == username:
                return None, 'Username already exists'
        
        new_user = {
            'id': str(uuid.uuid4()),
            'username': username,
            'password': generate_password_hash(password),
            'email': email,
            'role': role,
            'created_at': datetime.now().isoformat(),
            'last_login': None,
            'active': True
        }
        
        users_data['users'].append(new_user)
        AuthManager.save_users(users_data)
        
        return new_user, None
    
    @staticmethod
    def deactivate_user(user_id):
        """Deactivate user account"""
        users_data = AuthManager.load_users()
        
        for user in users_data.get('users', []):
            if user['id'] == user_id:
                user['active'] = False
                AuthManager.save_users(users_data)
                return True
        
        return False
    
    @staticmethod
    def get_all_users():
        """Get all users (admin only)"""
        users_data = AuthManager.load_users()
        return users_data.get('users', [])
    
    @staticmethod
    def get_activity_logs():
        """Get all activity logs (admin only)"""
        logs_data = AuthManager.load_logs()
        return logs_data.get('logs', [])


def token_required(f):
    """Decorator to check if token is valid"""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        # Check header for token
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            try:
                token = auth_header.split(' ')[1]
            except IndexError:
                return jsonify({'error': 'Invalid token format'}), 401
        elif 'X-Token' in request.headers:
            token = request.headers['X-Token']
        
        if not token:
            return jsonify({'error': 'Token is missing'}), 401
        
        payload, error = AuthManager.verify_token(token)
        if error:
            return jsonify({'error': error}), 401
        
        # Pass user info to the route
        request.user = payload
        return f(*args, **kwargs)
    
    return decorated


def admin_required(f):
    """Decorator to check if user is admin"""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not hasattr(request, 'user') or request.user.get('role') != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        
        return f(*args, **kwargs)
    
    return decorated


def user_required(f):
    """Decorator to check if user has regular user role"""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not hasattr(request, 'user') or request.user.get('role') not in ['user', 'admin']:
            return jsonify({'error': 'User access required'}), 403
        
        return f(*args, **kwargs)
    
    return decorated

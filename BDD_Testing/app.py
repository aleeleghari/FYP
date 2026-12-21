#!/usr/bin/env python
"""
Flask backend for BDD Testing Dashboard
Serves test results and provides API endpoints
"""

from flask import Flask, jsonify, render_template, request, send_file
from flask_cors import CORS
from datetime import datetime
import json
import os
from pathlib import Path
from io import BytesIO
import csv
from auth import AuthManager, token_required, admin_required, user_required
from export_reports import build_csv, build_excel, build_pdf, build_markdown, build_html
# smell_analysis.py is the single detection engine; it writes test_results.json
# directly (see results_to_dashboard()), so app.py only reads that file and
# re-runs smell_analysis.py as a subprocess to refresh it.
import subprocess
import sys
import time

app = Flask(__name__,
           static_folder='dashboard/static',
           template_folder='dashboard/templates')
# 50 MB cap on one upload request: a whole Gauge project folder (specs, concepts
# and step code) can now be uploaded at once, not just one file.
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
# Every uploaded file is two form parts (the file and its path). Flask's default
# of 1000 parts refused any folder with more than 500 files.
app.config['MAX_FORM_PARTS'] = 20000

# Enable CORS
CORS(app)

# Configuration — always resolve relative to this file so CWD cannot point
# analysis at a different/stale specs folder.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Results file the dashboard reads. Env-overridable so the dashboard can be
# pointed at another project's results (see run_on_project.py --serve); it was
# previously hard-coded, which made --serve silently show this project's own
# results instead of the analysed project's.
RESULTS_FILE = os.path.abspath(os.environ.get('RESULTS_FILE', os.path.join(BASE_DIR, 'test_results.json')))
# The detector's CSV report, kept beside the results it belongs to. When the
# dashboard serves another project (RESULTS_FILE overridden) the CSV used to
# default to THIS project's smell_report.csv, so analysing a real project
# overwrote it -- and single-file re-analysis then merged into the wrong file.
_DEFAULT_RESULTS = os.path.join(BASE_DIR, 'test_results.json')
SMELL_REPORT_CSV = os.path.abspath(os.environ.get(
    'SMELL_REPORT_CSV',
    os.path.join(BASE_DIR, 'smell_report.csv')
    if os.path.normcase(RESULTS_FILE) == os.path.normcase(_DEFAULT_RESULTS)
    else os.path.splitext(RESULTS_FILE)[0] + '_smells.csv'))
LOGS_DIR = os.path.join(BASE_DIR, 'logs')
SPECS_DIR = os.path.abspath(os.environ.get('SPECS_ROOT', os.path.join(BASE_DIR, 'specs')))
# Root of the Gauge project the NLP mapping (Phase 2) analyses: the folder that
# holds specs/ and step_impl/. Defaults to this project, but set PROJECT_ROOT to
# point the Traceability tab at any other Gauge project -- e.g. one of the real
# repositories under real_projects/ -- without editing code.
PROJECT_ROOT = os.path.abspath(os.environ.get('PROJECT_ROOT', BASE_DIR))

# ---------------------------------------------------------------------------
# Analysis source: the project above, or one set of uploaded files.
#
# Uploaded files used to be saved INTO the project's specs folder. A single
# uploaded spec was then compared with every project spec by the cross-file
# rules, and an upload with the same name as a project file overwrote it. Each
# upload is now kept in its own folder (uploads/<id>/files) and analysed as a
# set of its own: cross-file smells compare only the files uploaded together,
# and the whole project is compared only when the project itself is analysed.
# The dashboard shows one source at a time; switching does not change files.
# ---------------------------------------------------------------------------
import re
import shutil
import uuid

UPLOADS_DIR = os.path.abspath(os.environ.get('UPLOADS_DIR', os.path.join(BASE_DIR, 'uploads')))
_PROJECT_SOURCE = {'kind': 'project', 'id': None, 'specs_dir': SPECS_DIR, 'project_root': PROJECT_ROOT,
                   'results_file': RESULTS_FILE, 'smell_csv': SMELL_REPORT_CSV}
ACTIVE_SOURCE = dict(_PROJECT_SOURCE)
_UPLOAD_ID_RE = re.compile(r'^\d{8}-\d{6}-[0-9a-f]{6}$')
# What an upload may contain: specs and CSV spec data (analysed), concepts and
# step code (so the uploaded set can also be mapped to its implementation).
_UPLOAD_EXTENSIONS = ('.spec', '.csv', '.cpt', '.py', '.java')
_UPLOAD_NAMES = ('manifest.json',)


def _set_source(src):
    """Point every endpoint at another analysis source."""
    global SPECS_DIR, PROJECT_ROOT, RESULTS_FILE, SMELL_REPORT_CSV, ACTIVE_SOURCE
    ACTIVE_SOURCE = dict(src)
    SPECS_DIR = src['specs_dir']
    PROJECT_ROOT = src['project_root']
    RESULTS_FILE = src['results_file']
    SMELL_REPORT_CSV = src['smell_csv']
    _TRACEABILITY_CACHE.clear()
    _DEFINITION_CACHE.clear()


def _safe_rel_parts(name):
    """Split an uploaded file's relative path into safe components, or None.
    Refuses traversal ("..") and drive/absolute paths instead of 'fixing' them."""
    raw = (name or '').replace('\\', '/')
    if raw.startswith('/') or re.match(r'^[A-Za-z]:', raw):
        return None
    parts = [p for p in raw.split('/') if p not in ('', '.')]
    if not parts or any(p == '..' or re.search(r'[<>:"|?*\x00-\x1f]', p) for p in parts):
        return None
    return parts


def _save_upload(up, dest):
    """Save one uploaded file. False if the system refuses the path (on Windows,
    usually one over 260 characters), so one such file cannot fail the upload."""
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        up.save(dest)
        return True
    except OSError as e:
        app.logger.warning('Could not save uploaded file %s: %s', dest, e)
        return False


def _unsaved_note(unsaved):
    return (f' {len(unsaved)} file(s) could not be saved (the folder path may be too long): '
            f'{", ".join(u.rsplit("/", 1)[-1] for u in unsaved[:3])}.') if unsaved else ''


def _upload_meta(batch_id):
    with open(os.path.join(UPLOADS_DIR, batch_id, 'meta.json'), encoding='utf-8') as f:
        return json.load(f)


def _upload_source(batch_id):
    """Source dict for an upload folder (raises if it does not exist)."""
    if not _UPLOAD_ID_RE.match(batch_id or ''):
        raise FileNotFoundError(batch_id)
    base = os.path.join(UPLOADS_DIR, batch_id)
    meta = _upload_meta(batch_id)
    root = os.path.join(base, 'files', *meta.get('root_parts', []))
    specs = os.path.join(root, 'specs') if meta.get('specs_subdir') else root
    return {'kind': 'upload', 'id': batch_id, 'name': meta.get('name', batch_id),
            'specs_dir': os.path.abspath(specs), 'project_root': os.path.abspath(root),
            'results_file': os.path.join(base, 'results.json'),
            'smell_csv': os.path.join(base, 'smells.csv'), 'meta': meta}


def _list_uploads():
    out = []
    if os.path.isdir(UPLOADS_DIR):
        for d in sorted(os.listdir(UPLOADS_DIR), reverse=True):
            if not _UPLOAD_ID_RE.match(d):
                continue
            try:
                m = _upload_meta(d)
            except (OSError, ValueError):
                continue
            out.append({'id': d, 'name': m.get('name', d), 'created': m.get('created'),
                        'uploaded_by': m.get('uploaded_by'), 'spec_count': m.get('spec_count', 0),
                        'file_count': len(m.get('files', []))})
    return out


def _count_specs(specs_dir):
    """Spec files (.spec, and .csv spec data) a full analysis of this folder
    covers -- counted live, so the UI can say exactly what "Analyze all" scans."""
    n = 0
    for _, _, files in os.walk(specs_dir):
        n += sum(1 for f in files if f.lower().endswith(('.spec', '.csv')))
    return n


def _source_info():
    s = ACTIVE_SOURCE
    if s.get('kind') != 'upload':
        builtin = os.path.normcase(PROJECT_ROOT) == os.path.normcase(BASE_DIR)
        return {'kind': 'project', 'id': None, 'builtin': builtin,
                'name': os.path.basename(PROJECT_ROOT.rstrip(os.sep)) or PROJECT_ROOT,
                'spec_count': _count_specs(SPECS_DIR)}
    m = s.get('meta') or {}
    return {'kind': 'upload', 'id': s['id'], 'name': s.get('name'), 'builtin': False,
            'created': m.get('created'), 'uploaded_by': m.get('uploaded_by'),
            'spec_count': _count_specs(SPECS_DIR), 'file_count': len(m.get('files', []))}


def _source_label():
    i = _source_info()
    return f"Upload: {i['name']}" if i['kind'] == 'upload' else f"Project: {i['name']}"


_STEP_LINE_RE = re.compile(r'^\s*\*\s+\S', re.MULTILINE)


def _count_steps():
    """Number of '* ' step lines in the active source's .spec files (cheap,
    no NLP) -- recorded in History for every analysis session."""
    total = 0
    for root, _, files in os.walk(SPECS_DIR):
        for f in files:
            if f.endswith('.spec'):
                try:
                    with open(os.path.join(root, f), encoding='utf-8', errors='replace') as fh:
                        total += len(_STEP_LINE_RE.findall(fh.read()))
                except OSError:
                    pass
    return total


def _record_analysis_session(kind, duration_seconds, user):
    """Write one History session for a smell analysis (FR-008). History used to
    record only Traceability runs, so analysing or uploading specs never showed
    up there."""
    try:
        from collections import Counter
        from usage_history import HistoryManager, SessionRecord
        payload = load_results() or {}
        tests = payload.get('tests', [])
        by_type = Counter(s.get('type') for t in tests for s in (t.get('smellDetails') or []))
        rec = SessionRecord(project_path=PROJECT_ROOT, total_steps=_count_steps(),
                            total_smells=sum(by_type.values()), smells_by_type=dict(by_type),
                            mapping_accuracy=0.0, duration_seconds=round(duration_seconds, 3),
                            analyst_id=user, kind=kind, source=_source_label(),
                            total_specs=len(tests))
        HistoryManager(HISTORY_FILE).record_session(rec)
        return rec.session_id
    except Exception:
        return None

def run_smell_detection(timeout=900, target_file=None):
    """Run smell_analysis.py (the single detection engine) as a subprocess so it
    always re-reads specs fresh from disk and writes both smell_report.csv and
    RESULTS_FILE. Pass target_file to re-analyze just that one file (merged
    into the existing results) instead of the whole specs/ corpus -- see
    TARGET_FILE handling in smell_analysis.py's main(). Returns
    (success, stderr_or_none)."""
    env = {**os.environ, 'SPECS_ROOT': SPECS_DIR, 'RESULTS_FILE': RESULTS_FILE,
           'SMELL_REPORT_CSV': SMELL_REPORT_CSV}
    if target_file:
        env['TARGET_FILE'] = target_file
    result = subprocess.run(
        [sys.executable, os.path.join(BASE_DIR, 'smell_analysis.py')],
        capture_output=True, text=True, timeout=timeout, env=env,
    )
    if result.returncode != 0:
        return False, result.stderr
    return True, None

def load_results():
    """Load test results from JSON file (fresh read every request)."""
    if os.path.exists(RESULTS_FILE):
        try:
            with open(RESULTS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return None
    return None

def get_statistics(results):
    """Calculate test statistics"""
    if not results or 'tests' not in results:
        return {
            'total': 0,
            'passed': 0,
            'failed': 0,
            'error': 0,
            'pass_rate': 0,
            'execution_time': '0s'
        }
    
    tests = results['tests']
    total = len(tests)
    passed = sum(1 for t in tests if t['status'] == 'PASSED')
    failed = sum(1 for t in tests if t['status'] == 'FAILED')
    error = sum(1 for t in tests if t['status'] == 'ERROR')
    
    pass_rate = (passed / total * 100) if total > 0 else 0
    
    # Calculate execution time from individual test durations
    execution_time = '0s'
    try:
        total_duration = 0
        for test in tests:
            duration_str = test.get('duration', '0s')
            # Extract numeric value from duration string (e.g., "2.5s" -> 2.5)
            import re
            match = re.search(r'([0-9.]+)', duration_str)
            if match:
                total_duration += float(match.group(1))
        if total_duration > 0:
            execution_time = f"{total_duration:.1f}s"
    except:
        execution_time = results.get('execution_time', '0s')
    
    return {
        'total': total,
        'passed': passed,
        'failed': failed,
        'error': error,
        'pass_rate': round(pass_rate, 2),
        'execution_time': execution_time
    }

# ============================================================================
# AUTH ROUTES
# ============================================================================

@app.route('/login', methods=['GET'])
def login_page():
    """Serve login page"""
    return render_template('login.html')

@app.route('/api/login', methods=['POST'])
def login():
    """Login endpoint"""
    data = request.get_json()
    
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({'message': 'Missing credentials'}), 400
    
    token, error = AuthManager.authenticate(data['username'], data['password'])
    
    if error:
        AuthManager.log_activity('unknown', data.get('username', 'unknown'), 'LOGIN_FAILED', f'Failed login attempt: {error}')
        return jsonify({'message': error}), 401
    
    # Get user info
    user = None
    for u in AuthManager.get_all_users():
        if u['username'] == data['username']:
            user = {
                'id': u['id'],
                'username': u['username'],
                'email': u['email'],
                'role': u['role']
            }
            break
    
    return jsonify({
        'token': token,
        'user': user,
        'message': 'Login successful'
    }), 200

@app.route('/api/logout', methods=['POST'])
@token_required
def logout():
    """Logout endpoint"""
    user = request.user
    AuthManager.log_activity(user['user_id'], user['username'], 'LOGOUT', 'User logged out')
    return jsonify({'message': 'Logout successful'}), 200

@app.route('/api/verify-token', methods=['GET'])
@token_required
def verify_token():
    """Verify if token is valid"""
    user = request.user
    return jsonify({
        'valid': True,
        'user': {
            'id': user['user_id'],
            'username': user['username'],
            'role': user['role']
        }
    }), 200

# ============================================================================
# ADMIN ROUTES - User Management
# ============================================================================

@app.route('/api/admin/users', methods=['GET'])
@token_required
@admin_required
def get_users():
    """Get all users (admin only)"""
    users = AuthManager.get_all_users()
    # Remove passwords from response
    for user in users:
        user.pop('password', None)
    
    AuthManager.log_activity(request.user['user_id'], request.user['username'], 'VIEW_USERS', 'Viewed all users')
    
    return jsonify({'users': users}), 200

@app.route('/api/admin/users', methods=['POST'])
@token_required
@admin_required
def create_user():
    """Create new user (admin only)"""
    data = request.get_json()
    
    if not data or not data.get('username') or not data.get('password') or not data.get('email'):
        return jsonify({'message': 'Missing required fields'}), 400
    
    role = data.get('role', 'user')
    if role not in ['admin', 'user']:
        return jsonify({'message': 'Invalid role'}), 400
    
    new_user, error = AuthManager.add_user(data['username'], data['password'], data['email'], role)
    
    if error:
        return jsonify({'message': error}), 400
    
    new_user.pop('password', None)
    
    AuthManager.log_activity(request.user['user_id'], request.user['username'], 'CREATE_USER', 
                            f'Created new user: {data["username"]} with role {role}')
    
    return jsonify({'user': new_user, 'message': 'User created successfully'}), 201

@app.route('/api/admin/users/<user_id>/deactivate', methods=['POST'])
@token_required
@admin_required
def deactivate_user(user_id):
    """Deactivate user (admin only)"""
    if request.user['user_id'] == user_id:
        return jsonify({'message': 'Cannot deactivate yourself'}), 400
    
    success = AuthManager.deactivate_user(user_id)
    
    if not success:
        return jsonify({'message': 'User not found'}), 404
    
    AuthManager.log_activity(request.user['user_id'], request.user['username'], 'DEACTIVATE_USER', 
                            f'Deactivated user: {user_id}')
    
    return jsonify({'message': 'User deactivated successfully'}), 200

# ============================================================================
# ADMIN ROUTES - Activity Logs
# ============================================================================

@app.route('/api/admin/activity-logs', methods=['GET'])
@token_required
@admin_required
def get_activity_logs():
    """Get activity logs (admin only)"""
    logs = AuthManager.get_activity_logs()
    
    # Optional filtering by username
    username_filter = request.args.get('username')
    if username_filter:
        logs = [log for log in logs if log['username'] == username_filter]
    
    # Optional filtering by action
    action_filter = request.args.get('action')
    if action_filter:
        logs = [log for log in logs if log['action'] == action_filter]
    
    # Sort by timestamp descending
    logs = sorted(logs, key=lambda x: x['timestamp'], reverse=True)
    
    return jsonify({'logs': logs, 'total': len(logs)}), 200

@app.route('/api/admin/statistics', methods=['GET'])
@token_required
@admin_required
def get_admin_statistics():
    """Get admin statistics"""
    users = AuthManager.get_all_users()
    logs = AuthManager.get_activity_logs()
    
    stats = {
        'total_users': len(users),
        'active_users': sum(1 for u in users if u.get('active', True)),
        'admin_users': sum(1 for u in users if u['role'] == 'admin'),
        'regular_users': sum(1 for u in users if u['role'] == 'user'),
        'total_activities': len(logs),
        'login_count': sum(1 for log in logs if log['action'] == 'LOGIN'),
        'failed_logins': sum(1 for log in logs if log['action'] == 'LOGIN_FAILED')
    }
    
    AuthManager.log_activity(request.user['user_id'], request.user['username'], 'VIEW_ADMIN_STATS', 
                            'Viewed admin statistics')
    
    return jsonify(stats), 200

# ============================================================================
# ROUTES
# ============================================================================

@app.route('/')
def index():
    """Main dashboard page - frontend will verify token"""
    return render_template('dashboard.html')

@app.route('/api/results')
@token_required
@user_required
def get_results():
    """Get all test results"""
    results = load_results()
    if not results:
        return jsonify({'error': 'No test results found'}), 404
    
    stats = get_statistics(results)
    results['statistics'] = stats

    # The dashboard polls this every 10 s (auto-refresh) and passes auto=1.
    # Logging those polls flooded the capped activity log: 887 of its 1000
    # retained entries were VIEW_RESULTS, pushing real audit events out.
    if request.args.get('auto') != '1':
        AuthManager.log_activity(request.user['user_id'], request.user['username'], 'VIEW_RESULTS',
                                 'Viewed test results')

    return jsonify(results)

@app.route('/api/results/version')
@token_required
@user_required
def get_results_version():
    """Cheap change check for auto-refresh: the results file's mtime. The
    dashboard polls this and downloads the full /api/results payload (100+ KB)
    only when it changes, instead of re-fetching everything every 10 s."""
    try:
        version = os.path.getmtime(RESULTS_FILE)
    except OSError:
        version = 0
    return jsonify({'version': version})


@app.route('/api/statistics')
@token_required
@user_required
def get_stats():
    """Get test statistics"""
    results = load_results()
    stats = get_statistics(results)
    return jsonify(stats)

@app.route('/api/tests')
@token_required
@user_required
def get_tests():
    """Get list of tests"""
    results = load_results()
    if not results:
        return jsonify({'error': 'No test results found'}), 404
    
    return jsonify(results.get('tests', []))

@app.route('/api/tests/<test_name>')
@token_required
@user_required
def get_test_detail(test_name):
    """Get details of a specific test"""
    results = load_results()
    if not results:
        return jsonify({'error': 'No test results found'}), 404
    
    for test in results.get('tests', []):
        if test['name'] == test_name:
            return jsonify(test)
    
    return jsonify({'error': 'Test not found'}), 404

@app.route('/api/project')
@token_required
@user_required
def get_project_info():
    """Identify the Gauge project currently loaded, so the UI can say so.

    The dashboard analyses whichever project SPECS_ROOT / PROJECT_ROOT point at,
    and nothing on screen used to reveal which one -- during a demo that switches
    between this project's own fixture corpus and a downloaded real repository,
    the two are indistinguishable outside the Specs tab's file paths."""
    is_builtin = os.path.normcase(PROJECT_ROOT) == os.path.normcase(BASE_DIR)
    source = _source_info()
    is_upload = source['kind'] == 'upload'
    return jsonify({
        'name': source['name'] if is_upload else (os.path.basename(PROJECT_ROOT.rstrip(os.sep)) or PROJECT_ROOT),
        'project_root': PROJECT_ROOT,
        'specs_dir': SPECS_DIR,
        'results_file': RESULTS_FILE,
        # True  -> this project's own fixture corpus (specs/ in the repo)
        # False -> an external Gauge project (e.g. under real_projects/) or an upload
        'builtin': is_builtin and not is_upload,
        'kind': 'Uploaded files' if is_upload else ('Fixture corpus' if is_builtin else 'Real project'),
        'source': source,
        # Traceability modes available on this server (the UI shows only these).
        'mapping_modes': list(_representations()),
    })


@app.route('/api/source', methods=['GET'])
@token_required
@user_required
def get_source():
    """The source the dashboard is showing (the project or an upload) and the
    uploads that can be reopened."""
    return jsonify({'active': _source_info(), 'uploads': _list_uploads(),
                    'project_name': os.path.basename(_PROJECT_SOURCE['project_root'].rstrip(os.sep)),
                    'project_builtin': os.path.normcase(_PROJECT_SOURCE['project_root']) == os.path.normcase(BASE_DIR),
                    'project_spec_count': _count_specs(_PROJECT_SOURCE['specs_dir'])})


@app.route('/api/source', methods=['POST'])
@token_required
@user_required
def set_source():
    """Switch the dashboard to the project ({"kind": "project"}) or to an earlier
    upload ({"kind": "upload", "id": ...}). No file is changed."""
    body = request.get_json(silent=True) or {}
    kind = body.get('kind')
    if kind == 'project':
        _set_source(_PROJECT_SOURCE)
    elif kind == 'upload':
        try:
            _set_source(_upload_source(body.get('id', '')))
        except (OSError, ValueError):
            return jsonify({'status': 'error', 'message': 'Upload not found'}), 404
    else:
        return jsonify({'status': 'error', 'message': 'kind must be "project" or "upload"'}), 400
    if not os.path.exists(RESULTS_FILE):
        run_smell_detection()
    AuthManager.log_activity(request.user['user_id'], request.user['username'],
                             'SWITCH_SOURCE', _source_label())
    return jsonify({'status': 'ok', 'active': _source_info()})


@app.route('/api/uploads/<batch_id>', methods=['DELETE'])
@token_required
@user_required
def delete_upload(batch_id):
    """Delete one upload folder (never the project). If it is being shown, the
    dashboard switches back to the project."""
    if not _UPLOAD_ID_RE.match(batch_id or ''):
        return jsonify({'status': 'error', 'message': 'Upload not found'}), 404
    path = os.path.join(UPLOADS_DIR, batch_id)
    if not os.path.isdir(path):
        return jsonify({'status': 'error', 'message': 'Upload not found'}), 404
    if ACTIVE_SOURCE.get('id') == batch_id:
        _set_source(_PROJECT_SOURCE)
    shutil.rmtree(path, ignore_errors=True)
    AuthManager.log_activity(request.user['user_id'], request.user['username'],
                             'DELETE_UPLOAD', batch_id)
    return jsonify({'status': 'ok', 'active': _source_info()})


# Leading folders a file chosen in "add" mode may carry that already ARE the
# place it is being added to (a folder picked from a Gauge project).
_ADD_STRIP = {'.spec': ['specs'], '.csv': ['specs'], '.cpt': ['specs'],
              '.py': ['step_impl'], '.java': ['src', 'test', 'java']}


def _add_destination(src, parts, files_dir, by_name):
    """Path (relative to files_dir) for a file added to an existing upload.

    A file whose name matches exactly one file already in the set replaces it:
    that is an edited version of the same spec or step file. Any other file joins
    the set where Gauge expects it -- specs, CSV data and concepts in the specs
    folder, Python step code in step_impl/, Java step code in src/test/java/ --
    keeping any subfolders below the folder that was chosen."""
    fname = parts[-1]
    matches = by_name.get(fname.lower(), [])
    if len(matches) == 1:
        return matches[0]
    ext = os.path.splitext(fname)[1].lower()
    sub = parts[1:-1]                      # drop the chosen folder's own name
    strip = _ADD_STRIP.get(ext, [])
    if [p.lower() for p in sub[:len(strip)]] == strip:
        sub = sub[len(strip):]
    if ext in ('.spec', '.csv', '.cpt'):
        target = src['specs_dir']
    elif ext == '.py':
        target = os.path.join(src['project_root'], 'step_impl')
    elif ext == '.java':
        target = os.path.join(src['project_root'], 'src', 'test', 'java')
    else:                                  # manifest.json
        target = src['project_root']
    return os.path.relpath(os.path.join(target, *sub, fname), files_dir).replace(os.sep, '/')


def _write_upload_meta(batch_id, meta):
    with open(os.path.join(UPLOADS_DIR, batch_id, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2)


def _reanalyse_upload(batch_id, kind, started):
    """Show this upload and analyse ALL of its spec files again, so cross-file
    smells take the changed set into account. Returns (payload, smell_count) or
    raises RuntimeError with the analyser's error."""
    _set_source(_upload_source(batch_id))
    ok, err = run_smell_detection()
    if not ok:
        raise RuntimeError(err)
    payload = load_results() or {}
    smell_count = sum(len(t.get('smellDetails') or []) for t in payload.get('tests', []))
    _record_analysis_session(kind, time.time() - started, request.user['username'])
    return payload, smell_count


@app.route('/api/uploads/<batch_id>/files', methods=['POST'])
@token_required
@user_required
def add_upload_files(batch_id):
    """Add files to an earlier upload instead of starting a new one.

    New files join the set; a file with the same name as one already in it
    replaces that file (an edited version). The whole set is then analysed
    again, so cross-file smells compare the new files with the ones already
    there. Same multipart fields as /api/upload-spec."""
    started = time.time()
    try:
        src = _upload_source(batch_id)
    except (OSError, ValueError):
        return jsonify({'status': 'error', 'message': 'Upload not found'}), 404
    uploads = [f for f in request.files.getlist('files') if f and f.filename]
    if not uploads:
        return jsonify({'status': 'error', 'message': 'No file selected'}), 400
    rel_paths = request.form.getlist('paths')

    files_dir = os.path.join(UPLOADS_DIR, batch_id, 'files')
    meta = dict(src['meta'])
    existing = list(meta.get('files', []))
    by_name = {}
    for rel in existing:
        by_name.setdefault(rel.rsplit('/', 1)[-1].lower(), []).append(rel)

    added, replaced, skipped, invalid, unsaved = [], [], [], [], []
    for idx, up in enumerate(uploads):
        rel = rel_paths[idx] if idx < len(rel_paths) and rel_paths[idx] else up.filename
        parts = _safe_rel_parts(rel)
        if parts is None:
            invalid.append(rel)
            continue
        fname = parts[-1]
        if (os.path.splitext(fname)[1].lower() not in _UPLOAD_EXTENSIONS
                and fname.lower() not in _UPLOAD_NAMES):
            skipped.append('/'.join(parts))
            continue
        dest_rel = _add_destination(src, parts, files_dir, by_name)
        dest = os.path.abspath(os.path.join(files_dir, *dest_rel.split('/')))
        if os.path.commonpath([dest, os.path.abspath(files_dir)]) != os.path.abspath(files_dir):
            invalid.append(rel)
            continue
        if not _save_upload(up, dest):
            unsaved.append(dest_rel)
            continue
        if dest_rel in existing:
            replaced.append(dest_rel)
        else:
            added.append(dest_rel)
            existing.append(dest_rel)
            by_name.setdefault(fname.lower(), []).append(dest_rel)

    if not added and not replaced:
        msg = 'Invalid filename' if invalid and not skipped else 'No .spec, .csv, .cpt, .py or .java file in that selection'
        if unsaved:
            msg = 'Nothing was added.' + _unsaved_note(unsaved)
        return jsonify({'status': 'error', 'message': msg}), 400

    meta['files'] = existing
    meta['spec_count'] = _count_specs(src['specs_dir'])
    # A set first named after its only file ("login.spec") is no longer that one
    # file: give it the dated name loose-file sets get.
    if meta.get('auto_name') and meta['spec_count'] > 1 and meta.get('name', '').lower().endswith(('.spec', '.csv')):
        try:
            made = datetime.fromisoformat(meta.get('created', ''))
        except ValueError:
            made = datetime.now()
        meta['name'] = f'Uploaded files ({made:%d %b, %H:%M})'
    _write_upload_meta(batch_id, meta)
    try:
        payload, smell_count = _reanalyse_upload(batch_id, 'Files added', started)
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Files added but analysis failed: {e}'}), 500

    name = meta.get('name', batch_id)
    AuthManager.log_activity(
        request.user['user_id'], request.user['username'], 'ADD_UPLOAD_FILES',
        f'Added {len(added)} and replaced {len(replaced)} file(s) in "{name}"; {smell_count} smell(s) found')
    what = []
    if added:
        what.append(f'added {len(added)} new file{"s" if len(added) != 1 else ""}')
    if replaced:
        what.append(f'replaced {len(replaced)} file{"s" if len(replaced) != 1 else ""} with a newer version')
    return jsonify({
        'status': 'completed',
        'message': (f'{" and ".join(what).capitalize()} in “{name}”. All {meta["spec_count"]} spec files '
                    f'of this set were analyzed together again: {smell_count} smell(s) found.'
                    + (f' {len(skipped)} file(s) of other types were skipped.' if skipped else '')
                    + _unsaved_note(unsaved)),
        'added': added, 'replaced': replaced, 'files_skipped': skipped,
        'spec_count': meta['spec_count'], 'smell_count': smell_count,
        'source': _source_info(),
    })


@app.route('/api/uploads/<batch_id>/files', methods=['DELETE'])
@token_required
@user_required
def remove_upload_file(batch_id):
    """Remove one spec file from an upload (body {"name": <spec name>}, as the
    Specs list shows it) and analyse the remaining files together again."""
    started = time.time()
    try:
        src = _upload_source(batch_id)
    except (OSError, ValueError):
        return jsonify({'status': 'error', 'message': 'Upload not found'}), 404
    name = ((request.get_json(silent=True) or {}).get('name') or '').replace('\\', '/').lstrip('/')
    files_dir = os.path.abspath(os.path.join(UPLOADS_DIR, batch_id, 'files'))
    path = os.path.abspath(os.path.join(src['specs_dir'], name))
    try:
        inside = os.path.commonpath([path, files_dir]) == files_dir
    except ValueError:
        inside = False
    if not name or not inside or not os.path.isfile(path):
        return jsonify({'status': 'error', 'message': 'File not found in this upload'}), 404
    if _count_specs(src['specs_dir']) <= 1 and name.lower().endswith(('.spec', '.csv')):
        return jsonify({'status': 'error', 'message': 'This is the last spec file of the upload. '
                                                      'Delete the whole upload instead.'}), 400
    os.remove(path)
    meta = dict(src['meta'])
    rel = os.path.relpath(path, files_dir).replace(os.sep, '/')
    meta['files'] = [f for f in meta.get('files', []) if f != rel]
    meta['spec_count'] = _count_specs(src['specs_dir'])
    _write_upload_meta(batch_id, meta)
    try:
        payload, smell_count = _reanalyse_upload(batch_id, 'File removed', started)
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'File removed but analysis failed: {e}'}), 500
    AuthManager.log_activity(request.user['user_id'], request.user['username'], 'REMOVE_UPLOAD_FILE',
                             f'Removed {name} from "{meta.get("name", batch_id)}"')
    return jsonify({'status': 'completed',
                    'message': f'Removed {name}. The remaining {meta["spec_count"]} spec files were '
                               f'analyzed together again: {smell_count} smell(s) found.',
                    'spec_count': meta['spec_count'], 'smell_count': smell_count,
                    'source': _source_info()})


@app.route('/api/health')
def health():
    """Health check endpoint"""
    results = load_results()
    return jsonify({
        'status': 'healthy',
        'results_available': results is not None,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/download/results')
@token_required
@user_required
def download_results():
    """Download results as JSON"""
    results = load_results()
    if not results:
        return jsonify({'error': 'No test results found'}), 404
    
    return jsonify(results)

@app.route('/api/specs')
@token_required
@user_required
def get_specs():
    """Get list of test specifications (live from disk)."""
    import hashlib
    specs_dir = Path(SPECS_DIR)
    specs = []

    if specs_dir.exists():
        # rglob, not glob: real Gauge projects nest specs in subfolders (taiko,
        # getgauge/gauge-tests), and a non-recursive listing showed only the
        # handful sitting directly in specs/. Entries are named by their path
        # relative to the specs root, matching the identifier smell_analysis.py
        # writes, so the Specs tab and the Results tab agree on a spec's name.
        for spec_file in sorted(specs_dir.rglob('*.spec')):
            try:
                raw = spec_file.read_bytes()
                if raw.startswith(b'\xef\xbb\xbf'):
                    raw = raw[3:]
                content = raw.decode('utf-8', errors='replace')
                st = spec_file.stat()
                preview = content[:200] + ('...' if len(content) > 200 else '')
                specs.append({
                    'name': spec_file.relative_to(specs_dir).as_posix(),
                    'path': str(spec_file.resolve()),
                    'preview': preview,
                    'contentHash': hashlib.sha256(content.encode('utf-8')).hexdigest()[:16],
                    'fileMtime': getattr(st, 'st_mtime_ns', int(st.st_mtime * 1_000_000_000)),
                    'fileSize': st.st_size,
                })
            except OSError:
                pass

    return jsonify({'specs': specs, 'specs_dir': SPECS_DIR})

@app.route('/api/specs/<path:spec_name>/content')
@token_required
@user_required
def get_spec_content(spec_name):
    """Return the current on-disk contents of a .spec file (not cached results)."""
    import hashlib
    # Accept a specs-root-relative path (e.g. "terminologies/validation.spec"),
    # not just a basename, so nested specs in real projects can be opened.
    # basename() used to strip the folder, making them unreachable.
    name = spec_name.replace('\\', '/').lstrip('/')
    # .csv too: uploaded CSV spec data is analysed and listed in Results like a
    # .spec, and appending ".spec" to it made its Details view 404.
    if not name.lower().endswith(('.spec', '.csv')):
        name += '.spec'
    path = os.path.abspath(os.path.join(SPECS_DIR, name))
    # Containment check replaces basename()'s traversal protection: the resolved
    # path must still live inside SPECS_DIR, so "../.." escapes are refused.
    try:
        inside = os.path.commonpath([path, SPECS_DIR]) == SPECS_DIR
    except ValueError:      # different drives on Windows
        inside = False
    if not inside or not os.path.isfile(path):
        return jsonify({'error': 'Spec not found', 'path': path}), 404
    try:
        with open(path, 'rb') as f:
            raw = f.read()
        if raw.startswith(b'\xef\xbb\xbf'):
            raw = raw[3:]
        content = raw.decode('utf-8', errors='replace')
        st = os.stat(path)
        return jsonify({
            'name': name,
            'path': os.path.abspath(path),
            'content': content,
            'contentHash': hashlib.sha256(content.encode('utf-8')).hexdigest()[:16],
            'fileMtime': getattr(st, 'st_mtime_ns', int(st.st_mtime * 1_000_000_000)),
            'fileSize': st.st_size,
        })
    except OSError as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/project-file/content')
@token_required
@user_required
def get_project_file_content():
    """Return a mapped implementation source file from this Gauge project:
    a Python @step file under step_impl/, a Java @Step file anywhere in the
    project (normally src/test/java), or a .cpt concept file anywhere in the
    project (Gauge reads concepts from the whole tree, e.g. <root>/concepts)."""
    relative_path = request.args.get('path', '').replace('\\', '/')
    parts = relative_path.split('/')
    suffix = Path(relative_path).suffix.lower()
    if suffix == '.py':
        source_root = 'step_impl'
    elif suffix in ('.cpt', '.java'):
        source_root = ''
    else:
        source_root = None
    if (not relative_path or os.path.isabs(relative_path)
            or any(part in ('', '.', '..') for part in parts)
            or source_root is None
            or (source_root and parts[0] != source_root)):
        return jsonify({'error': 'Implementation source not found'}), 404

    root = os.path.realpath(PROJECT_ROOT)
    path = os.path.realpath(os.path.join(root, *parts))
    allowed_root = os.path.realpath(os.path.join(root, source_root)) if source_root else root
    try:
        inside_root = os.path.commonpath([root, path]) == root
        inside_source_root = os.path.commonpath([allowed_root, path]) == allowed_root
    except ValueError:
        inside_root = False
        inside_source_root = False
    if not inside_root or not inside_source_root or not os.path.isfile(path):
        return jsonify({'error': 'Implementation source not found'}), 404

    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as source:
            content = source.read()
    except OSError as e:
        return jsonify({'error': str(e)}), 500

    return jsonify({
        'path': relative_path,
        'content': content,
        'line': request.args.get('line', type=int) or 0,
    })


@app.route('/api/upload-spec', methods=['POST'])
@token_required
@user_required
def upload_spec():
    """
    Upload one or more files, or a whole folder, and analyse them as one set.

    Accepts multipart field "files" (many, each optionally paired with a
    "paths" entry holding its path inside the chosen folder) or the older
    single field "file". .spec and .csv files are analysed; .cpt concepts and
    .py / .java step code are kept so the uploaded set can also be mapped to
    its implementation; anything else is skipped and reported.

    The files are saved under uploads/<id>/files -- never into the project's
    specs folder -- and the dashboard switches to that upload. Cross-file smells
    therefore compare only the files uploaded together: a single uploaded file
    has no cross-file duplicates. Available to both 'user' and 'admin' roles.
    """
    import time
    started = time.time()
    uploads = [f for f in request.files.getlist('files') if f and f.filename]
    if not uploads and 'file' in request.files and request.files['file'].filename:
        uploads = [request.files['file']]
    if not uploads:
        return jsonify({'status': 'error', 'message': 'No file selected'}), 400
    rel_paths = request.form.getlist('paths')

    batch_id = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    base = os.path.join(UPLOADS_DIR, batch_id)
    files_dir = os.path.join(base, 'files')
    saved, skipped, invalid, unsaved = [], [], [], []
    for idx, up in enumerate(uploads):
        rel = rel_paths[idx] if idx < len(rel_paths) and rel_paths[idx] else up.filename
        parts = _safe_rel_parts(rel)
        if parts is None:
            invalid.append(rel)
            continue
        fname = parts[-1]
        if (os.path.splitext(fname)[1].lower() not in _UPLOAD_EXTENSIONS
                and fname.lower() not in _UPLOAD_NAMES):
            skipped.append('/'.join(parts))
            continue
        dest = os.path.join(files_dir, *parts)
        if not _save_upload(up, dest):
            unsaved.append('/'.join(parts))
            continue
        saved.append('/'.join(parts))

    spec_files = [s for s in saved if s.lower().endswith(('.spec', '.csv'))]
    if not spec_files:
        shutil.rmtree(base, ignore_errors=True)
        if invalid and not saved and not skipped:
            return jsonify({'status': 'error', 'message': 'Invalid filename'}), 400
        return jsonify({'status': 'error',
                        'message': 'No .spec or .csv file found in the upload'
                                   + (f' ({len(skipped)} other file(s) skipped)' if skipped else '')
                                   + ('.' + _unsaved_note(unsaved) if unsaved else '')}), 400

    # A folder upload keeps its own top folder (e.g. "my-project/specs/x.spec"):
    # use it as the project root, and its specs/ subfolder as the specs folder
    # when every spec lives there (so step code and concepts sit beside it, as
    # in a real Gauge project).
    tops = {s.split('/')[0] for s in saved}
    root_parts = [next(iter(tops))] if len(tops) == 1 and all('/' in s for s in saved) else []
    prefix = (root_parts[0] + '/') if root_parts else ''
    under_root = [s[len(prefix):] for s in spec_files]
    specs_subdir = bool(under_root) and all(s.startswith('specs/') for s in under_root)
    # A folder keeps its own name. Loose files get a dated name -- not "3 uploaded
    # files", which would be wrong as soon as files are added to the set.
    name = root_parts[0] if root_parts else (spec_files[0] if len(spec_files) == 1
                                              else f'Uploaded files ({datetime.now():%d %b, %H:%M})')
    meta = {'name': name, 'auto_name': not root_parts, 'created': datetime.now().isoformat(timespec='seconds'),
            'uploaded_by': request.user['username'], 'files': saved, 'skipped': skipped,
            'spec_count': len(spec_files), 'root_parts': root_parts, 'specs_subdir': specs_subdir}
    with open(os.path.join(base, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2)

    _set_source(_upload_source(batch_id))
    try:
        ok, err = run_smell_detection()
        if not ok:
            return jsonify({'status': 'error', 'message': f'Uploaded but analysis failed: {err}'}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Uploaded but analysis failed: {e}'}), 500

    payload = load_results() or {}
    tests = payload.get('tests', [])
    smell_count = sum(len(t.get('smellDetails') or []) for t in tests)
    session_id = _record_analysis_session('Upload', time.time() - started, request.user['username'])
    AuthManager.log_activity(
        request.user['user_id'], request.user['username'], 'UPLOAD_SPEC',
        f'Uploaded {len(spec_files)} spec file(s) as "{name}" ({len(saved)} saved, '
        f'{len(skipped)} skipped); {smell_count} smell(s) found')

    single = tests[0]['name'] if len(tests) == 1 else None
    return jsonify({
        'status': 'completed',
        'message': (f'{len(spec_files)} file(s) analyzed together: {smell_count} smell(s) found.'
                    + (' Cross-file checks compared only these files.' if len(spec_files) > 1 else
                       ' Only this file was checked (no cross-file comparison with the project).')
                    + (f' {len(skipped)} file(s) of other types were skipped.' if skipped else '')
                    + _unsaved_note(unsaved)),
        'upload_id': batch_id,
        'source': _source_info(),
        'file_name': single,
        'files_saved': len(saved),
        'files_skipped': skipped,
        'spec_count': len(spec_files),
        'smell_count': smell_count,
        'session_id': session_id,
        'statistics': get_statistics(payload) if payload else {},
    })

@app.route('/api/analyze-file/<path:filename>', methods=['POST'])
@token_required
@user_required
def analyze_one_file(filename):
    """Re-analyze a single spec/CSV file already in SPECS_DIR, merging its
    fresh result into the existing test_results.json without touching any
    other file's entry or timestamp -- much faster than 'Analyze All Specs'
    when you only changed one file."""
    # Accept a specs-root-relative path, not just a basename: real Gauge projects
    # nest specs in subfolders, and rejecting any name containing "/" made the
    # dashboard's per-file Re-analyze button fail with "Invalid filename" on every
    # nested spec. Traversal is refused by a containment check instead.
    name = (filename or '').replace('\\', '/').lstrip('/')
    path = os.path.abspath(os.path.join(SPECS_DIR, name))
    try:
        inside = os.path.commonpath([path, SPECS_DIR]) == SPECS_DIR
    except ValueError:      # different drives on Windows
        inside = False
    if not name or not inside:
        return jsonify({'status': 'error', 'message': 'Invalid filename'}), 400
    if not os.path.isfile(path):
        return jsonify({'status': 'error', 'message': f'{name} not found in specs directory'}), 404

    import time
    started = time.time()
    try:
        ok, err = run_smell_detection(target_file=name)
        if not ok:
            return jsonify({'status': 'error', 'message': err}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

    _record_analysis_session('Re-analysis', time.time() - started, request.user['username'])
    payload = load_results() or {}
    result = next((t for t in payload.get('tests', []) if t.get('name') == name), None)
    smell_count = len((result or {}).get('smellDetails') or [])

    AuthManager.log_activity(
        request.user['user_id'], request.user['username'],
        'ANALYZE_ONE_FILE', f'Re-analyzed {name}; {smell_count} smell(s) found',
    )

    return jsonify({
        'status': 'completed',
        'message': f'{name} re-analyzed: {(result or {}).get("status", "UNKNOWN")}, {smell_count} smell(s) found',
        'file_name': name,
        'result': result,
        'statistics': get_statistics(payload) if payload else {},
    })

@app.route('/api/run-tests', methods=['POST'])
@token_required
@user_required
def run_all_tests():
    """Re-run smell_analysis.py over every file of the active source (the
    project, or the shown upload) and refresh dashboard results. Cross-file
    smells are computed across exactly that set of files."""
    import time
    started = time.time()
    try:
        ok, err = run_smell_detection()
        if not ok:
            return jsonify({'status': 'error', 'message': err}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

    session_id = _record_analysis_session('Smell analysis', time.time() - started,
                                          request.user['username'])
    payload = load_results()
    stats = get_statistics(payload) if payload else {}
    test_count = stats.get('total', 0)
    smell_count = sum(
        len(t.get('smellDetails') or [])
        for t in (payload or {}).get('tests', [])
    )

    AuthManager.log_activity(
        request.user['user_id'],
        request.user['username'],
        'ANALYZE_SMELLS',
        f'Analyzed {test_count} spec(s); {smell_count} smell(s) found',
    )

    return jsonify({
        'status': 'completed',
        'message': (
            f'Re-analyzed all {test_count} spec file(s) of {_source_label()}. '
            f'{stats.get("failed", 0)} with smells, '
            f'{stats.get("passed", 0)} clean. '
            f'Total smells: {smell_count}.'
        ),
        'statistics': stats,
        'smell_count': smell_count,
        'specs_dir': SPECS_DIR,
        'results_file': RESULTS_FILE,
        'source': _source_info(),
        'session_id': session_id,
        'timestamp': (payload or {}).get('timestamp'),
    })

@app.route('/api/run-random', methods=['POST'])
@token_required
@user_required
def run_random_test():
    """Re-run smell_analysis.py (all files) and report on one randomly chosen spec."""
    import random

    # Recursive and specs-root-relative, matching the result names: a flat
    # listdir found nothing in projects that keep specs in subfolders.
    spec_files = sorted(p.relative_to(SPECS_DIR).as_posix()
                        for p in Path(SPECS_DIR).rglob('*.spec'))
    if not spec_files:
        return jsonify({'status': 'error', 'message': 'No .spec files found'}), 404
    chosen = random.choice(spec_files)

    try:
        ok, err = run_smell_detection()
        if not ok:
            return jsonify({'status': 'error', 'message': err}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

    payload = load_results() or {}
    stats = get_statistics(payload) if payload else {}
    new_result = next((t for t in payload.get('tests', []) if t.get('name') == chosen), None)

    AuthManager.log_activity(
        request.user['user_id'],
        request.user['username'],
        'ANALYZE_SPEC',
        f'Analyzed {chosen}: {(new_result or {}).get("status", "UNKNOWN")}',
    )

    return jsonify({
        'status': 'completed',
        'message': f'Analyzed {chosen}: {(new_result or {}).get("status", "UNKNOWN")}',
        'test_name': chosen,
        'test_status': (new_result or {}).get('status'),
        'smell_count': len((new_result or {}).get('smellDetails') or []),
        'content_hash': (new_result or {}).get('contentHash'),
        'statistics': stats,
    })

@app.route('/api/run-failed', methods=['POST'])
@token_required
@user_required
def run_failed_tests():
    """Re-run smell_analysis.py and report how many previously-smelly specs remain flagged."""
    results = load_results()
    if not results or not results.get('tests'):
        return jsonify({'status': 'error', 'message': 'No analysis results available'}), 404

    previously_failed = {
        t.get('name') for t in results['tests'] if t.get('status') in ('FAILED', 'ERROR')
    }
    if not previously_failed:
        return jsonify({
            'status': 'no_failed_tests',
            'message': 'No specs with smells to re-analyze',
            'count': 0,
        })

    try:
        ok, err = run_smell_detection()
        if not ok:
            return jsonify({'status': 'error', 'message': err}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

    results = load_results() or {}
    stats = get_statistics(results)
    updated = sum(1 for t in results.get('tests', []) if t.get('name') in previously_failed)

    AuthManager.log_activity(
        request.user['user_id'],
        request.user['username'],
        'REANALYZE_FAILED',
        f'Re-analyzed {updated} smelly spec(s)',
    )

    return jsonify({
        'status': 'completed',
        'message': f'Re-analyzed {updated} spec(s) that previously had smells',
        'tests_rerun': updated,
        'statistics': stats,
    })

@app.route('/api/stop-tests', methods=['POST'])
@token_required
@user_required
def stop_tests():
    """Smell analysis is synchronous; acknowledge stop and return current stats."""
    results = load_results()
    stats = get_statistics(results) if results else {}

    AuthManager.log_activity(
        request.user['user_id'],
        request.user['username'],
        'STOP_ANALYSIS',
        'Stop requested (analysis is synchronous)',
    )

    return jsonify({
        'status': 'stopped',
        'message': 'Analysis is synchronous; showing latest saved results',
        'statistics': stats,
    })

@app.route('/api/smell-summary')
@token_required
@user_required
def smell_summary():
    """Aggregate smell counts by type across the latest analysis results."""
    results = load_results()
    if not results:
        return jsonify({'error': 'No analysis results found'}), 404

    by_type = {}
    by_file = []
    total_smells = 0
    for test in results.get('tests', []):
        smells = test.get('smellDetails') or []
        total_smells += len(smells)
        by_file.append({
            'file': test.get('name'),
            'status': test.get('status'),
            'smell_count': len(smells),
        })
        for smell in smells:
            stype = smell.get('type', 'Unknown')
            by_type[stype] = by_type.get(stype, 0) + 1

    return jsonify({
        'total_smells': total_smells,
        'by_type': by_type,
        'by_file': by_file,
        'timestamp': results.get('timestamp'),
    })

@app.route('/api/export-pdf')
@token_required
@user_required
def export_pdf():
    """Export smell analysis results as a valid PDF file."""
    results = load_results()
    if not results:
        return jsonify({'error': 'No analysis results found'}), 404

    try:
        buf, mimetype, filename = build_pdf(results)
    except Exception as e:
        print(f"PDF export error: {e}")
        return jsonify({
            'error': 'PDF export failed',
            'details': str(e),
            'hint': 'Install reportlab: pip install reportlab',
        }), 500

    AuthManager.log_activity(
        request.user['user_id'], request.user['username'],
        'EXPORT_PDF', 'Exported smell report as PDF',
    )
    return send_file(
        buf,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
        max_age=0,
    )

@app.route('/api/export-excel')
@token_required
@user_required
def export_excel():
    """Export smell analysis results as a valid Excel workbook."""
    results = load_results()
    if not results:
        return jsonify({'error': 'No analysis results found'}), 404

    try:
        buf, mimetype, filename = build_excel(results)
    except Exception as e:
        print(f"Excel export error: {e}")
        return jsonify({
            'error': 'Excel export failed',
            'details': str(e),
            'hint': 'Install openpyxl: pip install openpyxl',
        }), 500

    AuthManager.log_activity(
        request.user['user_id'], request.user['username'],
        'EXPORT_EXCEL', 'Exported smell report as Excel',
    )
    return send_file(
        buf,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
        max_age=0,
    )

def export_csv_file():
    """Export smell analysis results as CSV (UTF-8 with BOM)."""
    results = load_results()
    if not results:
        return jsonify({'error': 'No analysis results found'}), 404

    buf, mimetype, filename = build_csv(results)
    return send_file(
        buf,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
        max_age=0,
    )

@app.route('/api/export-csv')
@token_required
@user_required
def export_csv():
    """API endpoint for CSV export"""
    results = load_results()
    if not results:
        return jsonify({'error': 'No analysis results found'}), 404

    AuthManager.log_activity(
        request.user['user_id'], request.user['username'],
        'EXPORT_CSV', 'Exported smell report as CSV',
    )
    return export_csv_file()

@app.route('/api/export-markdown')
@token_required
@user_required
def export_markdown():
    """Export smell analysis results as a human-readable Markdown report."""
    results = load_results()
    if not results:
        return jsonify({'error': 'No analysis results found'}), 404
    try:
        buf, mimetype, filename = build_markdown(results)
    except Exception as e:
        return jsonify({'error': 'Markdown export failed', 'details': str(e)}), 500
    AuthManager.log_activity(request.user['user_id'], request.user['username'],
                             'EXPORT_MARKDOWN', 'Exported smell report as Markdown')
    return send_file(buf, mimetype=mimetype, as_attachment=True,
                     download_name=filename, max_age=0)

@app.route('/api/export-html')
@token_required
@user_required
def export_html():
    """Export smell analysis results as a human-readable HTML report."""
    results = load_results()
    if not results:
        return jsonify({'error': 'No analysis results found'}), 404
    try:
        buf, mimetype, filename = build_html(results)
    except Exception as e:
        return jsonify({'error': 'HTML export failed', 'details': str(e)}), 500
    AuthManager.log_activity(request.user['user_id'], request.user['username'],
                             'EXPORT_HTML', 'Exported smell report as HTML')
    return send_file(buf, mimetype=mimetype, as_attachment=True,
                     download_name=filename, max_age=0)

# ============================================================================
# NLP MAPPING / TRACEABILITY / SEGMENTATION / HISTORY (FR-004/005/006/007/008)
# ============================================================================

HISTORY_FILE = os.path.abspath(os.environ.get('HISTORY_FILE', os.path.join(BASE_DIR, 'history.json')))


# Cache the (expensive) traceability computation keyed by representation +
# a fingerprint of the spec/impl files. Repeated "Run Mapping" clicks with no
# file changes return instantly instead of re-running the whole NLP pipeline.
_TRACEABILITY_CACHE = {}


def _project_fingerprint():
    """Hash of every mapping input's path + mtime; changes whenever any file
    the traceability computation reads changes. Covers exactly what
    gauge_parser.load_project reads: specs under SPECS_DIR, @step files under
    step_impl/, and .cpt concepts anywhere in the project (concepts are mapping
    targets, so editing one must invalidate the cache)."""
    import hashlib
    from gauge_parser import _walk_project
    entries = []

    def add(path):
        try:
            entries.append(f"{os.path.abspath(path)}|{os.path.getmtime(path)}")
        except OSError:
            pass

    for root, _, files in os.walk(SPECS_DIR):
        for f in files:
            if f.endswith(('.spec', '.md', '.cpt')):
                add(os.path.join(root, f))
    for root, _, files in os.walk(os.path.join(PROJECT_ROOT, 'step_impl')):
        for f in files:
            if f.endswith('.py'):
                add(os.path.join(root, f))
    for root, files in _walk_project(PROJECT_ROOT):
        for f in files:
            if f.endswith(('.cpt', '.java')):
                add(os.path.join(root, f))
    h = hashlib.sha256()
    for entry in sorted(set(entries)):
        h.update(entry.encode('utf-8'))
    return h.hexdigest()


def _representations():
    """Mapping modes this server can run. 'sbert' (Sentence-BERT) appears only
    when the optional sentence-transformers package is installed."""
    from mapping_engine import sbert_available
    return ('tfidf', 'combined') + (('sbert',) if sbert_available() else ())


def _compute_traceability(representation):
    from mapping_smells import run_mapping_pipeline
    from report_generator import build_cli_summary
    # SPECS_DIR, not a hard-coded <PROJECT_ROOT>/specs: run_on_project.py
    # auto-detects projects whose spec folder lives elsewhere, and the mapping
    # then saw zero specs while the Results tab showed them all.
    if representation in ('combined', 'sbert'):
        res = run_mapping_pipeline(PROJECT_ROOT, representation=representation,
                                   specs_subdir=SPECS_DIR)
    else:
        from segmentation import Segmenter
        from mapping_engine import MappingEngine
        from feature_extractor import FeatureExtractor
        res = run_mapping_pipeline(
            PROJECT_ROOT, segmenter=Segmenter(nlp=None),
            engine=MappingEngine(extractor=FeatureExtractor(nlp=None),
                                 representation='tfidf'),
            specs_subdir=SPECS_DIR)
    matrix = res['matrix']
    project = res['project']

    # Phase 2 maps spec steps to Python @step and Java @Step implementations.
    # On a JavaScript/C#/Ruby Gauge project there are none, so every step is
    # compared against almost nothing and lands as "Orphaned". That number is a
    # statement about the project's language, not about the mapping, so say so
    # explicitly instead of presenting a meaningless coverage figure.
    from gauge_parser import implementation_language
    impl_count = len(project.impls)
    concept_count = len(project.concepts)
    applicable = impl_count > 0
    notice = None
    if not applicable:
        lang = ''
        try:
            with open(os.path.join(PROJECT_ROOT, 'manifest.json'), encoding='utf-8') as f:
                lang = (json.load(f).get('Language') or '').strip()
        except (OSError, ValueError):
            pass
        notice = (
            "No Python @step or Java @Step implementations were found"
            + (f" (manifest language: {lang})" if lang else "")
            + ". Mapping supports step code written in Python and Java, so "
              "specification steps have almost nothing to map to and are "
              "reported as orphaned. Smell detection is language-agnostic and "
              "works on this project."
        )

    from mapping_smells import weak_line
    return {
        'summary': build_cli_summary(matrix, res['mapping_smells']),
        # Mapped links scoring below this are reported as "Weak Step Mapping";
        # the UI flags those rows so the smell is visible, not just counted.
        # It follows the mode's own threshold (score scales differ by mode).
        'threshold': matrix.threshold,
        'weak_threshold': weak_line(matrix),
        'segment_counts': res['segment_counts'],
        'coverage': round(matrix.coverage * 100, 1),
        'links': matrix.to_rows(),
        'mapping_smells': res['mapping_smells'],
        'mapping_applicable': applicable,
        'mapping_notice': notice,
        'impl_language': implementation_language(project),
        'impl_count': impl_count,
        'concept_count': concept_count,
        'unmapped_impls': [
            {'function': im.function, 'step_text': im.step_text, 'file': im.file,
             'path': im.source_path, 'line': im.line_no, 'kind': im.kind}
            for im in matrix.unmapped_impls
        ],
    }


@app.route('/api/traceability')
@token_required
@user_required
def get_traceability():
    """Run the NLP mapping pipeline over the Gauge project and return the
    traceability matrix, segment distribution, and mapping-level smells.
    ?representation=combined uses embeddings (slower, semantic); default 'tfidf'
    is fast/deterministic. Results are cached until spec/impl files change.
    Records the run as a usage-history session."""
    import time
    from usage_history import HistoryManager, build_session_record
    representation = request.args.get('representation', 'tfidf')
    allowed = _representations()
    if representation not in allowed:
        # Anything else used to run the tfidf path silently while echoing the
        # bogus name back, so the UI/history mislabelled what had been computed.
        return jsonify({'status': 'error',
                        'message': f"representation must be one of {', '.join(allowed)}"}), 400

    key = (representation, _project_fingerprint())
    started = time.time()
    from_cache = key in _TRACEABILITY_CACHE
    try:
        if not from_cache:
            _TRACEABILITY_CACHE.clear()   # keep only the current fingerprint
            _TRACEABILITY_CACHE[key] = _compute_traceability(representation)
        payload = _TRACEABILITY_CACHE[key]
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500
    duration = round(time.time() - started, 3)

    # record a usage-history session (FR-008); non-fatal if it can't write
    try:
        rec = build_session_record(payload['summary'], project_path=PROJECT_ROOT,
                                   analyst_id=request.user['username'],
                                   duration_seconds=duration)
        rec.kind = 'Mapping'
        rec.source = _source_label()
        HistoryManager(HISTORY_FILE).record_session(rec)
        session_id = rec.session_id
    except Exception:
        session_id = None

    AuthManager.log_activity(request.user['user_id'], request.user['username'],
                             'RUN_TRACEABILITY',
                             f"Mapping ({representation}): "
                             f"{payload['summary']['mapped']}/{payload['summary']['total_steps']} mapped"
                             f"{' [cached]' if from_cache else ''}")

    return jsonify({
        'status': 'completed',
        'representation': representation,
        'duration_seconds': duration,
        'from_cache': from_cache,
        'session_id': session_id,
        **payload,
    })


# Parsed project (specs, step code, concepts) for go-to-definition, keyed by the
# same fingerprint as the traceability cache.
_DEFINITION_CACHE = {}


def _definition_index():
    from gauge_parser import load_project, concepts_as_impls, gauge_step_signature
    key = _project_fingerprint()
    if key not in _DEFINITION_CACHE:
        _DEFINITION_CACHE.clear()
        project = load_project(PROJECT_ROOT, specs_subdir=SPECS_DIR)
        index = {}
        for impl in list(project.impls) + concepts_as_impls(project.concepts):
            index.setdefault(gauge_step_signature(impl.step_text), []).append(impl)
        sub_steps = {gauge_step_signature(c.name): c.sub_steps for c in project.concepts}
        _DEFINITION_CACHE[key] = (index, sub_steps)
    return _DEFINITION_CACHE[key]


def _impl_json(impl):
    path = impl.source_path.replace('\\', '/')
    lang = ('Concept' if impl.kind == 'concept' else 'Java' if path.endswith('.java')
            else 'Python' if path.endswith('.py') else '')
    return {'kind': impl.kind, 'language': lang, 'function': impl.function,
            'step_text': impl.step_text, 'path': path, 'line': impl.line_no, 'file': impl.file}


@app.route('/api/step-definition')
@token_required
@user_required
def step_definition():
    """Go to definition (Ctrl+click on a step in the dashboard's spec view).

    Resolves a step exactly the way Gauge does -- by its text with every
    argument replaced by a placeholder -- to the Python @step function, Java
    @Step method or concept that implements it. For a concept, each of its
    steps is resolved too, so the code behind the concept is one click away.
    When Gauge's exact rule finds nothing, the NLP mapping's suggestion for
    that step (if a mapping has been run) is returned and marked as such.

    Query: ?text=<step text>  or  ?spec=<spec id>&line=<1-based line>."""
    from gauge_parser import gauge_step_signature
    text = (request.args.get('text') or '').strip()
    spec = request.args.get('spec')
    line = request.args.get('line', type=int) or 0
    has_table = request.args.get('table') in ('1', 'true')
    if not text and spec and line:
        path = os.path.abspath(os.path.join(SPECS_DIR, spec.replace('\\', '/').lstrip('/')))
        try:
            inside = os.path.commonpath([path, SPECS_DIR]) == SPECS_DIR
        except ValueError:
            inside = False
        if inside and os.path.isfile(path):
            with open(path, encoding='utf-8-sig', errors='replace') as f:
                lines = f.read().splitlines()
            if 0 < line <= len(lines):
                m = re.match(r'^\s*\*\s+(.*)$', lines[line - 1])
                text = m.group(1).strip() if m else ''
                # A data table directly under the step is one more argument.
                k = line
                while k < len(lines) and not lines[k].strip():
                    k += 1
                has_table = k < len(lines) and lines[k].lstrip().startswith('|')
    if not text:
        return jsonify({'status': 'error', 'message': 'Not a step line'}), 400

    index, sub_steps = _definition_index()
    sig = gauge_step_signature(text, has_table)
    if has_table and sig not in index and gauge_step_signature(text) in index:
        sig = gauge_step_signature(text)     # implemented without the table argument
    definitions = []
    for impl in index.get(sig, []):
        d = _impl_json(impl)
        if impl.kind == 'concept':
            d['steps'] = []
            for st in sub_steps.get(sig, []):
                targets = [_impl_json(t) for t in index.get(gauge_step_signature(st), [])]
                d['steps'].append({'text': st, 'definitions': targets})
        definitions.append(d)

    suggested = None
    if not definitions and spec and line:
        for payload in _TRACEABILITY_CACHE.values():
            for link in payload.get('links', []):
                if link.get('spec_file') == spec and int(link.get('step_line') or 0) == line \
                        and link.get('status') == 'MAPPED' and link.get('impl_path'):
                    suggested = {'path': link['impl_path'], 'line': link.get('impl_line') or 0,
                                 'function': link.get('impl_function'),
                                 'similarity': link.get('similarity')}
    return jsonify({'status': 'ok', 'step': text, 'definitions': definitions, 'suggested': suggested})


@app.route('/api/history')
@token_required
@user_required
def get_history():
    """List past analysis sessions (FR-008-03/04). Optional ?project= and
    ?smell= filters."""
    from usage_history import HistoryManager
    mgr = HistoryManager(HISTORY_FILE)
    project = request.args.get('project')
    smell = request.args.get('smell')
    if smell:
        sessions = mgr.filter_by_smell(smell, project)
    else:
        sessions = mgr.list_sessions(project)
    return jsonify({'sessions': sessions, 'count': len(sessions)})


@app.route('/api/history/trend')
@token_required
@user_required
def get_history_trend():
    """Smell-count trend between the two most recent sessions of the same kind
    (FR-008-05) for the source being shown."""
    from usage_history import HistoryManager
    project = request.args.get('project', PROJECT_ROOT)
    trend = HistoryManager(HISTORY_FILE).trend(project, kind=request.args.get('kind'))
    if trend is None:
        return jsonify({'status': 'insufficient_data',
                        'message': 'Need at least two sessions for a trend'}), 200
    return jsonify(trend)


# Static files (/static/...) are served by Flask's built-in static route from
# static_folder='dashboard/static' configured above.

# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    return jsonify({'error': 'Internal server error'}), 500

@app.errorhandler(413)
def file_too_large(error):
    """Handle uploads exceeding MAX_CONTENT_LENGTH"""
    return jsonify({'status': 'error', 'message': 'Upload too large (the limit is 50 MB or 10,000 files)'}), 413

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs(LOGS_DIR, exist_ok=True)

    # Ensure the dashboard has fresh smell results on first launch
    if not os.path.exists(RESULTS_FILE):
        print("No test_results.json found — running initial smell analysis...")
        try:
            ok, err = run_smell_detection()
            if not ok:
                print(f"Initial analysis failed: {err}")
        except Exception as e:
            print(f"Initial analysis failed: {e}")

    print("\n" + "=" * 60)
    print("Gauge Test Smell Dashboard")
    print("=" * 60)
    print("\nServer starting at: http://localhost:5000")
    print("Login:              http://localhost:5000/login")
    print("Analyze specs:      POST /api/run-tests")
    print("Smell summary:      GET  /api/smell-summary")
    print("\n" + "=" * 60 + "\n")

    # Debug mode is OFF by default. With debug=True Flask serves the Werkzeug
    # interactive debugger, which allows arbitrary code execution from the
    # browser -- and this binds 0.0.0.0, so on a conference or campus network
    # anyone who can reach the port gets a Python console. Set BDD_DEBUG=1 for
    # local development (that also enables the auto-reloader).
    debug = os.environ.get('BDD_DEBUG', '').lower() in ('1', 'true', 'yes')
    host = os.environ.get('BDD_HOST', '127.0.0.1')
    port = int(os.environ.get('BDD_PORT', '5000'))
    if debug:
        print('[WARN] debug mode ON: the Werkzeug debugger is reachable at '
              f'{host}:{port}. Do not use on an untrusted network.\n')
    app.run(debug=debug, port=port, host=host)

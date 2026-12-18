# Clean Login Flow
=================

A parameterized happy-path login with no test smells.

## Successful login
tags: smoke, clean

* Open the store homepage
* Log in with username <username> and password <password>
* Verify welcome message contains <username>
* Log out the customer

| username | password   |
|----------|------------|
| alice    | secret123  |


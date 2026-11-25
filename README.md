# Accounting System

A web-based accounting system developed using Django and Python.

## Technology Stack

- Python 3.13.5
- Django 5.2.4
- MySQL 8.0
- SQLite3
- JavaScript
- HTML / CSS
- Bootstrap
- Tomselect

## Project Structure

```text
AccountingSystem/
├── Accounting/           # Django project configuration
├── accounting_system/    # Main accounting application
│   ├── v10000/           # Application version 10000
├── server_backup/        # MySQL dump files folder
├── server_sqlite3/       # Imported sqlite3 databases
├── server_logs/          # Server logs (capturing only requests to server)
├── server_launcher/      # Contains the server_launcher.py
├── manage.py
├── requirements.txt
├── server_launcher.exe   # Starts the server
├── web.config            # IIS configuration
└── README.md
```

## Requirements

- MySQL Server
- Python 3.13.5
- Django 5.2.4
- Required Python packages in `requirements.txt` inside Accounting folder
- mDNS

## Installation

1. Install Python 3.13.5 and MySQL Server 8.0
2. Add mysql bin folder to `PATH` in system environment
3. Restart the computer
4. Clone the repository:
   ```bash
   git clone https://github.com/zxcvasdfqwer1234/AccountingSystem.git
   ```
5. Navigate to the project directory:
   ```bash
   cd AccountingSystem
   ```
6. Run server_launcher.exe
7. Select virtual environment (venv) folder
8. Refresh dependencies
9. Create and configure .env file
   ```bash
      DJANGO_APPLICATION=Accounting
      DEFAULT_USER_PASSWORD=default password of each user added
      SECRET_KEY=a fernet sha256 key
      SALT_KEY=any text can be used as salt
      DATABASE_NAME=mysql name (not sqlite3)
      DATABASE_HOST=mysql host
      DATABASE_PORT=mysql port
      DATABASE_USER=mysql user
      DATABASE_PASSWORD=mysql password
      SERVER_HOSTNAME=mdns hostname
      SERVER_HOSTNAME2=mdns 2nd hostname (not yet used as next.js is not yet added, can be blank as of now)
      ALLOWED_HOSTS=127.0.0.1,localhost
      CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:3000,http://localhost:3000, (Add all trusted origin including of next.js) next.js is still not working and can be ignored
      CORS_ALLOWED_ORIGINS=http://127.0.0.1:3000http://localhost:3000, (not yet used as next.js is not yet added, can be blank as of now)
   ```
   Configure any text after = of each line
11. Select MySQL (Recommended) or SQLite3 as database
12. Start the server

## ACCOUNTING FUNCTIONS
Primarily for Philippine Local Government Unit

- Journalized Transactions `| Collections | Deposits |Cash Disbursements | Check Disbursements | Liquidation | General`
- Fund Accounting
- Special Accounts
- Ledgers `| General | Subsidiary | Tax`
- Trial Balance
- Bank Reconciliation (Manual flagging of entries, no bank statement importing for now)

The following functions are still not working:
- Individual Receipts
- Budget
- All financial reports

## Database
Database `migration` and `collectstatic` always run when starting the server.<br>
SQLite3 is portable for quick viewing away from server and is not designed for running the server. Select MySQL.

## Launcher
Compile launcher to exe using `pyinstaller`.

1. Install Python 3.13.5
   ```bash
   https://www.python.org/ftp/python/3.13.5/python-3.13.5-amd64.exe
   ```
2. Restart the computer
3. Clone the repository
   ```bash
   git clone https://github.com/zxcvasdfqwer1234/AccountingSystem.git
   ```
4. Go to AccountingSystem
   ```bash
   cd AccountingSystem
   ```
5. Create virtual environment (venv) on preferred folder (Can be inside or outside of AccountingSystem)
   ```bash
   python -m venv venv
   ```
6. Run virtual environment
   ```bash
   venv\Scripts\activate
   ```
7. Go to accounting_launcher
   ```bash
   cd server_launcher
   ```
8. Compile launcher
   ```bash
   pyinstaller server_launcher.spec
   ```
9. Copy compiled server_launcher.exe from `dist` folder to the root folder of the AccountingSystem
10. Run server_launcher.exe (Requiring administrator privileges for autostart)
   
## Deployment
The project supports deployment on Windows Server using IIS.

Refer to the deployment configuration and server-specific requirements before deploying.

This is made for small scale users only and to be deployed at local area network (LAN) and not publicly due to security reasons but can be configured at your own risk.

## License
Private repository. All rights reserved.

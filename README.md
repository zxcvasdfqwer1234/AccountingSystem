## Accounting System
A web-based accounting system developed using Django and Python.

## Functions
Primarily for my personal use

- Journalized Transactions `| Collections | Deposits |Cash Disbursements | Check Disbursements | Liquidation | General`
- Fund Accounting
- Special Accounts
- Ledgers `| General | Subsidiary | Tax`
- Trial Balance
- Bank Reconciliation (Manual flagging of entries, no bank statement importing for now)

The following functions are still not working:
- Individual Receipts (May not be continued)
- Budget
- All financial reports


Still needs a lot of optimization.

## Technology
- Python 3.13.5
- Django 5.2.4
- MySQL 8.0
- SQLite3
- JavaScript
- HTML / CSS
- Bootstrap
- Tomselect
- mDNS

## Requirements
- [MySQL Server](https://dev.mysql.com/downloads/windows/installer/8.0.html)
- [Python 3.13.5](https://www.python.org/ftp/python/3.13.5/python-3.13.5-amd64.exe)
- Required Python packages in `requirements.txt`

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

## Installation
1. Install Python 3.13.5 and MySQL Server 8.0
2. Add mysql bin folder to `PATH` in system environment
3. Restart the computer (must to continue)
4. Get the latest release files from https://github.com/zxcvasdfqwer1234/AccountingSystemReleases/releases
5. Download the latest zip and update.bat
6. Create a folder where you want to place your server files
7. Extract the zip file and copy update.bat to your selected folder
8. Create and configure .env file on your selected folder
   ```bash
      DJANGO_APPLICATION=Accounting
      DEFAULT_USER_PASSWORD=default password of each user added
      SECRET_KEY=a fernet sha256 key (auto added on first run of server)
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
   Configure any text after = of each line<br>
   Any changes with .env you must exit server_launcher.exe if is running
9. Run server_launcher.exe
10. Select virtual environment (venv) folder
11. Refresh dependencies
12. Select MySQL (Recommended) or SQLite3 as database
13. Start the server

## Update
1. Exit server_launcher.exe and stop all of its processes in the task manager (Cannot overwrite files if still running and may continue update but some files will conflict and causes errors)
2. Run update.bat and wait to finish updating (This will get the latest zip from release repo)
3. Run server_launcher.exe and start the server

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
This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
Third-party dependencies are subject to their respective licenses. See [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES/) for details.

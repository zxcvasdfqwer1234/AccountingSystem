# Accounting System

A web-based accounting system developed using Django and Python.

## Technology Stack

- Python 3.13.5
- Django 5.2
- MySQL
- SQLite3
- JavaScript
- HTML / CSS
- Bootstrap
- Tomselect

## Project Structure

```text
AccountingSystem/
├── Accounting/           # Django project configuration
│   ├── settings.py
│   ├── requirements.txt
├── accounting_backup/ 
├── accounting_logs/ 
├── accounting_system/    # Main accounting application
│   ├── v10000/           # Application version 10000
├── manage.py
├── requirements.txt
├── web.config            # IIS configuration
└── README.md
```

## Requirements

- MySQL Server
- Python 3.13.5
- Django 5.2.4
- Required Python packages in `requirements.txt` inside Accounting folder

## Installation

1. Install Python 3.13.5 and MySQL Server.
   
2. Add both bin folders to `PATH` in system environment
    
3. Restart the computer
   
4. Clone the repository:

   ```bash
   git clone https://github.com/zxcvasdfqwer1234/AccountingSystem.git
   ```

5. Navigate to the project directory:

   ```bash
   cd AccountingSystem
   ```

6. Run accounting.exe
   
7. Select venv folder

8. Refresh dependencies

9. Create and configure .env file
   
10. Select MySQL or SQLite3 as database
    
11. Run the server

## ACCOUNTING FUNCTIONS
Primarily for Philippine Local Government Unit

Journalized Transactions
|Collections|Deposits|Cash Disbursements|Check Disbursements|Liquidation|General
Fund Accounting
Special Accounts
Ledgers
|General|Subsidiary|Tax
Trial Balance
Bank Reconciliation (Manual flagging of entries, no bank statement importing for now)

The following functions are still not working:
RECEIPTS
BUDGET
ALL FINANCIAL REPORTS

## Database Notice
Migration and collectstatic always run when starting the server.
SQLITE3 is only for portable for quick viewing away from server and is not designed for running the server. Select MySQL.

## Deployment
The project supports deployment on Windows Server using IIS.

Refer to the deployment configuration and server-specific requirements before deploying.

## License
Private repository. All rights reserved.

import datetime
from django.db.models import Aggregate, CharField

class CumulativeAccount:
    def __init__(self,request):
        self.token = "suspense_cumulative"
        self.account_code = "Suspense"
        self.account_code_alt = ""
        self.account_name = "Cumulative Account"
        self.account_class = "equity"
        self.account_class_sub = ""
        self.account_type = "cumulative"
        self.account_description = "Add appropriate cumulative account then modify journal to use the created account"
        self.account_balance = "credit"
        self.account_nominal = "permanent"

class SuspenseAccount:
    def __init__(self, request):
        self.token = "suspense_account"
        self.account_group = ""
        self.account_code = "Suspense"
        self.account_code_alt = ""
        self.account_name = "Account"
        self.account_class = ""
        self.account_class_sub = ""
        self.account_type = ""
        self.account_description = "Add appropriate chart account then modify journal to use the created account"
        self.account_balance = ""
        self.account_nominal = "permanent"

class NonCashflowItem:
    def __init__(self,request):
        self.token = "non_cashflow"
        self.cashflow_code = ""
        self.cashflow_name = "Non Cashflow Transaction"
        self.cashflow_class = ""
        self.cashflow_class_sub = ""

class UndetermineCashflow:
    def __init__(self,request):
        self.token = "undetermined"
        self.cashflow_code = ""
        self.cashflow_name = "Undetermined Cash Flows"
        self.cashflow_class = ""
        self.cashflow_class_sub = ""
        
class InternalCashflowItem:
    def __init__(self,request):
        self.token = "internal_cashflow"
        self.cashflow_code = ""
        self.cashflow_name = "Internal Transaction"
        self.cashflow_class = ""
        self.cashflow_class_sub = ""

class CollectionCashflowItem:
    def __init__(self,request):
        self.token = "collection_cashflow"
        self.cashflow_code = ""
        self.cashflow_name = "Cash Collection"
        self.cashflow_class = ""
        self.cashflow_class_sub = ""

class GroupConcat(Aggregate):
    output_field = CharField()

    def __init__(self, expression, distinct=False, separator=",", **extra):
        self.distinct = distinct
        self.separator = separator
        super().__init__(expression, **extra)

    def as_mysql(self, compiler, connection, **extra_context):
        distinct = "DISTINCT " if self.distinct else ""

        return super().as_sql(
            compiler,
            connection,
            function="GROUP_CONCAT",
            template=f"%(function)s({distinct}%(expressions)s SEPARATOR '{self.separator}')",
            **extra_context,
        )

    def as_sqlite(self, compiler, connection, **extra_context):
        distinct = "DISTINCT " if self.distinct else ""

        if self.distinct:
            template = "%(function)s(DISTINCT %(expressions)s)"
        else:
            template = f"%(function)s(%(expressions)s, '{self.separator}')"

        return super().as_sql(
            compiler,
            connection,
            function="GROUP_CONCAT",
            template=template,
            **extra_context,
        )
    
year = datetime.date.today().year
forbidden_html = f"""
    <html>
      <head>
        <style>
          body {{
            font-family: Arial, sans-serif;
            background: #f4f6f8;
            margin: 0;
            padding: 0;
          }}
          .error-box {{
            max-width: 600px;
            margin: 80px auto;
            background: #fff;
            padding: 40px;
            border-radius: 10px;
            box-shadow: 0 6px 16px rgba(0,0,0,0.1);
            text-align: center;
          }}
          h1 {{
            color: #e74c3c;
            margin-bottom: 20px;
            font-size: 28px;
          }}
          p {{
            color: #2c3e50;
            font-size: 16px;
            margin: 10px 0;
          }}
          ul {{
            text-align: left;
            margin: 20px auto;
            padding: 0;
            max-width: 400px;
          }}
          li {{
            margin: 8px 0;
            padding-left: 20px;
            color: #34495e;
            font-size: 15px;
            list-style-type: disc;
          }}
          .footer {{
            margin-top: 30px;
            font-size: 14px;
            color: #7f8c8d;
          }}
        </style>
      </head>
      <body>
        <div class="error-box">
          <h1>403 Forbidden</h1>
          <p>Your are not authorized to access this resource.</p>
          <p>You can try the following:</p>
          <ul>
            <li>Contact the administrator to allow access</li>
            <li>Clear browser cache and cookies</li>
            <li>Contact the developer if the issue persists</li>
          </ul>
          <div class="footer">
            &copy; {year}, Pat Anthony Q. Nalugon. All rights reserved.
            <a href="mailto:nalugon222@gmail.com">nalugon222@gmail.com</a>
          </div>
        </div>
      </body>
    </html>
    """
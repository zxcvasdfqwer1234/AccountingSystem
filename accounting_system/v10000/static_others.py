   
REPORT_TYPE = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["position",          "Financial Position"],
        ["performance",       "Financial Performance"],
        ["equity",            "Net Assets"],
        ["cashflow"           "Cash Flows"],
        ["note",              "Notes to Financial Statements"],
        ["journal",           "Journals"],
        ["ledger",            "Ledgers"],
        ["tb",                "Trial Balance"],
        ["subsidiary",        "Subsidiaries"],
        ["property",          "Properties"],
    ]
]

ACCOUNT_TYPE_ASSET = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["normal",          "Normal Account"],
        ["cash",            "Cash Control Account"],
        ["petty",           "Petty Cash Control Account"],
        ["bank",            "Bank Control Account"],
        ["subsidiary",      "Subsidiary Control Account"],
        ["inventory",       "Inventory Account"],
        ["property_inv",    "Investment Property Account"],
        ["property",        "Property, Plant, and Equipment Account"],
        ["bio",             "Biological Assets Account"],
        ["intangible",      "Intangible Assets Account"],
        ["others",          "Others Assets Account"],
        ["progress",        "Construction in Progress Account"],
        ["tax",             "Tax Control Account"],
        ["adjunct",         "Adjunct Account"],
        ["contra",          "Contra Account"],
        ["contra_imp",      "Contra Account (Impairment)"],
        ["contra_dep",      "Contra Account (Depreciation)"],
        ["contra_ada",      "Contra Account (Doubtful)"],
    ]
]

ACCOUNT_TYPE_LIABILITY = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["normal",          "Normal Account"],
        ["subsidiary",      "Subsidiary Control Account"],
        ["tax",             "Tax Control Account"],
        ["adjunct",         "Adjunct Account"],
        ["contra",          "Contra Account"],
        ["contra_imp",      "Contra Account (Impairment)"],
        ["contra_dep",      "Contra Account (Depreciation)"],
        ["contra_ada",      "Contra Account (Doubtful)"],
    ]
]

ACCOUNT_CATEGORY_FP = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["current",                   "Current"],
        ["noncurrent",                "Non Current"],
        ["auto",                      "Auto"],
    ]
]

ACCOUNT_TYPE_EQUITY = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["normal",          "Equity Account"],
        ["oci",             "Other Comprehensive Income Account"],
        ["cumulative",      "Cumulative Account"],
        ["summary",         "Income and Expense Summary"],
        ["prior",           "Prior Period Error"],
        ["policy",          "Change in Policy"],
    ]
]

ACCOUNT_TYPE_PL = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["normal",          "Normal"],
        ["subsidiary",      "Subsidiary Control Account"],
        ["adjunct",         "Adjunct Account"],
        ["contra",          "Contra Account"],
        ["contra_imp",      "Contra Account (Impairment)"],
        ["contra_dep",      "Contra Account (Depreciation)"],
        ["contra_ada",      "Contra Account (Doubtful)"],
    ]
]

ACCOUNT_CATEGORY_PL = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["income",                 "Income Account"],
        ["expense",                "Expense Account"],
    ]
]

CASHFLOW_CATEGORY = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["operating_inflow",                 "Operating Inflow"],
        ["operating_outflow",                "Operating Outflow"],
        ["investing_inflow",                 "Investing Inflow"],
        ["investing_outflow",                "Investing Outflow"],
        ["financing_inflow",                 "Financing Inflow"],
        ["financing_outflow",                "Financing Outflow"],
    ]
]

SUBSIDIARY_TYPE = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["regular",         "Regular"],
        ["amortized",       "Amortized"],
    ]
]

PROPERTY_TYPE = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["land",                   "Land"],
        ["road_network",           "Road Networks"],
        ["infrastructure",         "Infrastructures"],
        ["bldg",                   "Building and Structures"],
        ["others",                 "Others"],
    ]
]

PROPERTY_TYPE2 = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["main",                        "Main Structure"],
        ["structure",                   "Structure"],
        ["aircon",                      "Airconditioning System"],
        ["lift",                        "Elevators / Escalators"],
        ["others",                      "Others"],
    ]
]

PROPERTY_TYPE3 = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["main",                        "Road System"],
        ["road",                        "Road Lot"],
        ["pavement",                    "Pavement"],
        ["drainage",                    "Draining and Slope Protection Structures"],
        ["others",                      "Others"],
    ]
]

PROPERTY_TYPE4 = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["main",                        "Land"],
        ["improvement",                 "Land Improvement"],
        ["others",                      "Others"],
    ]
]

AMORTIZATION_FREQUENCY = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["monthly",                     "Monthly"],
        ["quarterly",                   "Quarterly"],
        ["semistral",                   "Semi Annually"],
        ["annually",                    "Annually"],
    ]
]

AMORTIZATION_METHOD = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["none",                        "Not Amortized/Depreciated"],
        ["straight",                    "Staight Line"],
        ["declining",                   "Declining"],
        ["double",                      "Double Declining"],
        ["bullet",                      "Bullet"],
        ["annuity",                     "Annuity"],
    ]
]

FORM_TYPE = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["jev",                "Journal Entry Voucher"],
        ["ledger",             "General Ledger"],
        ["general",            "General Journal"],
        ["liquidation",        "Special Journal - Liquidation"],
        ["cash",               "Special Journal - Cash"],
        ["check",              "Special Journal - Check"],
        ["collection",         "Special Journal - Collection"],
        ["trial",              "Trial Balance"],
        ["position",           "Financial Position"],
        ["performance",        "Financial Performance"],
        ["equity",             "Net Assets"],
        ["cashflow",           "Cashflows"],
        ["notes",              "Notes to Financial Statements"],
    ]
]

ENTRY_CONTROL = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                         label]
        ["subsequent",                  "Adjustments / Subsequent"],
        ["recognition",                 "Receipts / Recognition"],
        ["derecognition",               "Transfers / Derecognition"],
    ]
]

FIELD_DISPLAY_NAMES = {
    "specials": "Special Account",
    "recordItem": "Account",
    "debit": "Debit",
    "credit": "Credit",
    "control_bank": "Bank",
    "control_cashflow": "Cashflow",
    "control_sub": "Subsidiary",
    "control_sub_tax": "Tax Classification",
    "control_sub_part": "Subsidiary Particulars",
    "control_inventory": "Inventory",
    "control_inventory_type": "Inventory Type",
    "control_inventory_qty": "Inventory Quantity",
    "control_inventory_unit": "Inventory Unit",
    "control_ppe": "PPE",
    "control_ppe_type": "PPE Type",
    "control_ppe_qty": "PPE Quantity",
    "control_ppe_unit": "PPE Unit",
}
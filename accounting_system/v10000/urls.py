from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.utils.decorators import method_decorator
from . import(dashboard_home,dashboard_logs,
              dashboard_admin,dashboard_user,
              dashboard_entity,dashboard_settings,
              dashboard_cashflows,dashboard_charts,
              dashboard_setup,dashboard_others,
              dashboard_transactions,dashboard_transactions_bypass,dashboard_transactions_import,dashboard_import,
              dashboard_ledger,dashboard_budget,dashboard_recon_bank,
              dashboard_report,dashboard_form
)
from .utils.decorators import rate_limit_ip

@method_decorator(rate_limit_ip("POST", "10/m"), name="dispatch")
class RateLimitedLoginView(LoginView):
    pass

urlpatterns = [
    path('login/', RateLimitedLoginView.as_view(template_name="registration/login.html"), name='login'),
    path('logout/', LogoutView.as_view(next_page="/"), name='logout'),

    path('', dashboard_home.dashboard_view, name='dashboard'),
    path('verse/', dashboard_home.verse, name='verse'),
    path('heartbeat/', dashboard_home.heartbeat, name='heartbeat'),

    path('logs/', dashboard_logs.logs_view, name='logs_view'),
    path('logs/more/', dashboard_logs.logs_more, name='logs_more'),
    path('logs/form/',dashboard_logs.log_form, name='logs_form'),

    path('administrator/', dashboard_admin.admin_view, name='admin_view'),
    path('administrator/get/', dashboard_admin.admin_get, name='admin_get'),
    path('administrator/delete/', dashboard_admin.admin_delete, name='admin_delete'),
    path('administrator/reset/', dashboard_admin.admin_reset, name='admin_reset'),
    path('administrator/deact/', dashboard_admin.admin_deact, name='admin_deact'),
    path('administrator/react/', dashboard_admin.admin_react, name='admin_react'),
    path('administrator/logout/', dashboard_admin.admin_logout, name='admin_logout'),

    path('storage/get/', dashboard_admin.storage_get, name='storage_get'),
    path('storage/delete/', dashboard_admin.storage_delete, name='storage_delete'),

    path('ip/enable/', dashboard_admin.ip_enable, name='ip_enable'),
    path('ip/disable/', dashboard_admin.ip_disable, name='ip_disable'),

    path('user/', dashboard_user.user_view, name='user_view'),
    path('user/get/', dashboard_user.user_get, name='profile_get'),
    path('user/save/', dashboard_user.user_save, name='profile_save'),

    path('entity/', dashboard_entity.entity_view, name='entity_view'),
    path('entity/run/', dashboard_entity.entity_run, name='entity_run'),
    path('entity/get/', dashboard_entity.entity_get, name='entity_get'),
    path('entity/remove/', dashboard_entity.entity_delete, name='entity_delete'),
    path('entity/save/', dashboard_entity.entity_save, name='entity_save'),
     
    path('settings/', dashboard_settings.settings_view, name='settings_view'),
    path('settings/get/', dashboard_settings.settings_get, name='settings_get'),
    path('settings/save/', dashboard_settings.settings_save, name='settings_save'),
    path('settings/report/', dashboard_settings.settings_report, name='settings_report'),
    path('settings/report/control', dashboard_settings.settings_report_control, name='settings_report_control'),

    path('account/', dashboard_charts.chart_view, name='chart_view'),
    path('account/get/',dashboard_charts.account_get, name='account_get'),
    path('account/cat/',dashboard_charts.account_cat, name='account_cat'),
    path('account/par/',dashboard_charts.account_par, name='account_par'),
    path('account/code/',dashboard_charts.account_code, name='account_code'),
    path('account/multi/',dashboard_charts.account_multi, name='account_multi'),
    path('account/delete/',dashboard_charts.account_delete, name='account_delete'),
    path('account/journals/', dashboard_charts.account_journal,name='account_journal'),
    
    path('account/sub_account/get/', dashboard_charts.sub_account_get,name='sub_account_get'),
    path('account/sub_account/multi/', dashboard_charts.sub_account_multi,name='sub_account_multi'),
    path('account/sub_account/delete/', dashboard_charts.sub_account_delete,name='sub_account_delete'),
    
    path('budget/', dashboard_budget.budget_view, name='budget_view'),
    path('budget/get/', dashboard_budget.budget_get, name='budget_get'),
    path('budget/delete/', dashboard_budget.budget_delete, name='budget_delete'),
    path('budget/entries/', dashboard_budget.budget_entries, name='budget_entries'),
    path('budget/journals/', dashboard_budget.budget_journal, name='budget_journal'),

    path('group/get/',dashboard_charts.group_get, name='group_get'),
    path('group/cat/',dashboard_charts.group_cat, name='group_cat'),
    path('group/code/',dashboard_charts.group_code, name='group_code'),
    path('group/delete/',dashboard_charts.group_delete, name='group_delete'),
    path('group/multi/',dashboard_charts.group_multi, name='group_multi'),
    
    path('cashflow/', dashboard_cashflows.cashflow_view, name='cashflow_view'),
    path('cashflow/get/', dashboard_cashflows.cashflow_get, name='cashflow_get'),
    path('cashflow/code/', dashboard_cashflows.cashflow_code, name='cashflow_code'),
    path('cashflow/multi/', dashboard_cashflows.cashflow_multi, name='cashflow_multi'),
    path('cashflow/delete/', dashboard_cashflows.cashflow_delete, name='cashflow_delete'),
    
    path('setup/<str:setup>/', dashboard_setup.setup_view, name='setup_view'),
    path('setup/<str:setup>/get/', dashboard_setup.setup_get, name='setup_get'),
    path('setup/<str:setup>/multi/', dashboard_setup.setup_multi, name='setup_multi'),
    path('setup/<str:setup>/journals/', dashboard_setup.setup_journal, name='setup_journal'),
    path('setup/<str:setup>/delete/', dashboard_setup.setup_delete, name='setup_delete'),

    path('report/report_jev/', dashboard_report.report_jev, name='report_jev'),
    path('report/report_print/', dashboard_report.report_print, name='report_print'),
    path('report/lists/', dashboard_report.report_list, name='report_list'),
    path('report/<str:report>/', dashboard_report.report_view, name='report_view'),
    path('report/<str:report>/journals', dashboard_report.report_journal_view, name='report_journal'),

    path('forms/', dashboard_form.form_view, name='form_view'),
    path('forms/get/', dashboard_form.form_get, name='form_get'),
    path('forms/reorder/', dashboard_form.form_reorder, name='form_reorder'),
    path('forms/delete/', dashboard_form.form_delete, name='form_delete'),

    path('other/merge/', dashboard_others.merge_data, name='merge_data'),

    path('other/multi/',dashboard_others.other_multi, name='other_multi'),
    path('other/<str:other>/', dashboard_others.other_view, name='other_view'),
    path('other/<str:other>/get/', dashboard_others.other_get, name='other_get'),
    path('other/<str:other>/enable/', dashboard_others.other_enable, name='other_enable'),
    path('other/<str:other>/disable/', dashboard_others.other_disable, name='other_disable'),
    path('other/<str:other>/entry/', dashboard_others.other_amortize_get, name='other_amortize_get'),
    path('other/<str:other>/amortize/', dashboard_others.other_amortize, name='other_amortize'),
    path('other/<str:other>/delete/', dashboard_others.other_delete, name='other_delete'),
    
    path('transaction/', dashboard_transactions.transaction_view,name='transaction_view'),
    path('transaction/regular/', dashboard_transactions.transaction_regular, name='transaction_regular'),
    path('transaction/beginning/', dashboard_transactions.transaction_beginning, name='transaction_beginning'),
    path('transaction/collection/', dashboard_transactions.transaction_collection, name='transaction_collection'),
    path('transaction/entries/', dashboard_transactions.transaction_entries, name='transaction_entries'),
    path('transaction/entry_get/', dashboard_transactions.transaction_entry_get, name='transaction_entry_get'),
    path('transaction/entry_rem_get/', dashboard_transactions.transaction_entry_rem_get, name='transaction_entry_rem_get'),
    path('transaction/cashflow_get/', dashboard_transactions.transaction_cashflow_get, name='transaction_cashflow_get'),
    path('transaction/journal_get/', dashboard_transactions.transaction_journal_get, name='transaction_journal_get'),
    path('transaction/save/', dashboard_transactions.transaction_save, name='transaction_save'),
    path('transaction/delete/', dashboard_transactions.transaction_delete, name='transaction_delete'),
    path('transaction/approved/', dashboard_transactions.transaction_approved, name='transaction_approved'),
    path('transaction/modify/', dashboard_transactions.transaction_modify, name='transaction_modify'),
    path('transaction/account/', dashboard_transactions.transaction_account_type, name='transaction_account_type'),
    path('transaction/account_type/', dashboard_transactions.transaction_account_entry_type, name='transaction_account_entry_type'),
    path('transaction/account_multi/', dashboard_transactions.transaction_account_type_multi, name='transaction_account_type_multi'),
    path('transaction/entries_multi/', dashboard_transactions.transaction_entries_multi, name='transaction_entries_multi'),
    path('transaction/attachment/', dashboard_transactions.transaction_attachment_view, name='transaction_attachment_view'),
    path('transaction/unapproved/', dashboard_transactions.unapproved_journal, name='unapproved_journal'),
    path('transaction/lastest/', dashboard_transactions.last_journal, name='last_journal'),
    path('transaction/<str:edit>/data/', dashboard_transactions.transaction_get_data, name='transaction_get_data'),
    path('transaction/<str:journal_token>/<str:mode>/', dashboard_transactions.transaction_get, name='transaction_get'),
    path('transaction/<str:journal_token>/<str:budget_mode>/budget/', dashboard_transactions.transaction_budget_get, name='transaction_budget_get'),
    path('transaction/<str:journal_token>/<str:attachment_mode>/attachment/', dashboard_transactions.transaction_attachment_get, name='transaction_attachment_get'),
    
    path('recon/', dashboard_recon_bank.bank_recon_view, name='bank_recon_view'),
    path('recon/get/', dashboard_recon_bank.bank_recon_get, name='bank_recon_get'),
    path('recon/multi/', dashboard_recon_bank.bank_recon_multi, name='bank_recon_multi'),
    path('recon/toggle/', dashboard_recon_bank.bank_recon_toggle, name='bank_recon_toggle'),
    path('recon/multi_toggle/', dashboard_recon_bank.bank_recon_multi_toggle, name='bank_recon_multi_toggle'),
    path('recon/delete/', dashboard_recon_bank.bank_recon_delete, name='bank_recon_delete'),
    path('recon/reset/', dashboard_recon_bank.bank_recon_reset, name='bank_recon_reset'),

    path('import/transaction/', dashboard_transactions_import.transaction_bulk_view, name='transaction_bulk_view'),
    path('import/check/', dashboard_transactions_import.transaction_bulk_check, name='transaction_bulk_check'),
    path('import/save/', dashboard_transactions_import.transaction_bulk_save, name='transaction_bulk_save'),

    path('ledger/', dashboard_ledger.ledger_view,name='ledger_view'),
    path('ledger/journals/', dashboard_ledger.ledger_journal,name='ledger_journal'),

    path('import/', dashboard_import.import_view, name='import_view'),
    path('import/bank/', dashboard_import.import_bank_view, name='import_bank_view'),
    

    
    # path('bypass/bypass_transaction_approve/', dashboard_transactions_bypass.transaction_approved_bypass, name='transaction_approved_bypass'),
    # path('bypass/bypass_transaction_edit/', dashboard_transactions_bypass.transaction_edit_bypass, name='transaction_edit_bypass'),
    # path('bypass/bypass_others_edit/', dashboard_transactions_bypass.other_edit_bypass, name='other_edit_bypass'),
    # path('bypass/bypass_cashflow_toggle/', dashboard_transactions_bypass.cashflow_toggle_bypass, name='cashflow_toggle_bypass'),
    # path('bypass/creator/', dashboard_transactions_bypass.creator_bypass, name='creator_bypass')
]
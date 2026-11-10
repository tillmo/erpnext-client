from __future__ import annotations

from typing import TYPE_CHECKING, Any

import company
import utils
from api import Api, LIMIT
from api_wrapper import gui_api_wrapper
from settings import TAX_ACCOUNTS, INCOME_DIST_ACCOUNTS, PAYABLE_ACCOUNTS, \
                     RECEIVABLE_ACCOUNTS, INCOME_ACCOUNTS
from datetime import date, datetime, timedelta
import csv
import os
import report

if TYPE_CHECKING:
    from company import Company

def invoice_for_payment(payment_entry: str) -> dict[str, Any] | None:
    pe = Api.api.get_doc('Payment Entry',payment_entry)
    try:
        inv = pe['references'][0]['reference_name']
        doctype = pe['references'][0]['reference_doctype']
        inv = Api.api.get_doc(doctype,inv)
        return inv
    except Exception:
        return None

def add_party_acc(account_entry: dict[str, Any],ref_je: tuple[str, str] | None=None) -> dict[str, Any]:
    account = account_entry['account']
    if isinstance(account, str):
        return account_entry
    else:
        account_entry['party_type'] = account['party_type']
        account_entry['party'] = account['party']
        account_entry['account'] = account['account']
        if ref_je and ((ref_je[1]=='Pay' and account_entry['debit']) \
                       or (ref_je[1]=='Receive' and account_entry['credit'])):
            account_entry['reference_type'] = 'Journal Entry' 
            account_entry['reference_name'] = ref_je[0]
            account_entry['is_advance'] = 'Yes'
        return account_entry

def add_party(account_entries: list[dict[str, Any]],ref_je: tuple[str, str] | None=None) -> list[dict[str, Any]]:
    return [add_party_acc(account_entry,ref_je) for account_entry in account_entries]

def journal_entry(company: Company,account: str | dict[str, Any],against_account: str | dict[str, Any],
                  debit: float,credit: float,title: str,
                  remark: str,date: str,cheque_no: str | None=None) -> dict[str, Any]:
    #print("company;account;against_account;debit;credit;title;remark;date;cheque_no\n{};{};{};{};{};{};{};{};{}".format(company.name,account,against_account,str(debit).replace(".",","),str(credit).replace(".",","),title,remark.replace("\n"," "),date,cheque_no))
    #return
    account_entries = [{'account': account,
         'cost_center': company.cost_center,
         'debit': debit,
         'debit_in_account_currency': debit,
         'credit': credit,
         'credit_in_account_currency': credit },
        {'account': against_account,
         'cost_center': company.cost_center,
         'debit': credit,
         'debit_in_account_currency': credit,
         'credit': debit,
         'credit_in_account_currency': debit}]
    account_entries = add_party(account_entries)
    entry: dict[str, Any] = {'doctype' : 'Journal Entry',
             'title': title,
             'voucher_type': 'Journal Entry',
             'company': company.name,
             'finance_book' : company.default_finance_book,
             'posting_date': date,
             'user_remark': remark,
             'accounts':account_entries}
    if cheque_no:
        entry['cheque_no'] = cheque_no
        entry['cheque_date'] = date
    #print(entry)
    j = gui_api_wrapper(Api.api.insert,entry)
    print("Buchungssatz {} erstellt".format(j['name']))
    return j

def journal_entry3(company: Company,account: str | dict[str, Any],against_account1: str | dict[str, Any],
                   against_account2: str | dict[str, Any],amount1: float,amount2: float,title: str,remark: str,
                   date: str,cheque_no: str | None=None,ref_je: tuple[str, str] | None=None) -> dict[str, Any]:
    if amount1 < 0:
        debit: float = 0
        credit: float = -amount1-amount2
        debit1: float = -amount1
        credit1: float = 0
        debit2: float = -amount2
        credit2: float = 0
    else:
        debit = amount1+amount2
        credit = 0
        debit1 = 0
        credit1 = amount1
        debit2 = 0
        credit2 = amount2
    account_entries = [{'account': account,
         'cost_center': company.cost_center,
         'debit': debit,
         'debit_in_account_currency': debit,
         'credit': credit,
         'credit_in_account_currency': credit},
        {'account': against_account1,
         'cost_center': company.cost_center,
         'debit': debit1,
         'debit_in_account_currency': debit1,
         'credit': credit1,
         'credit_in_account_currency': credit1},
        {'account': against_account2,
         'cost_center': company.cost_center,
         'debit': debit2,
         'debit_in_account_currency': debit2,
         'credit': credit2,
         'credit_in_account_currency': credit2}]
    account_entries = add_party(account_entries,ref_je)
    entry: dict[str, Any] = {'doctype' : 'Journal Entry',
             'title': title,
             'voucher_type': 'Journal Entry',
             'company': company.name,
             'finance_book' : company.default_finance_book,
             'posting_date': date,
             'user_remark': remark,
             'accounts':account_entries}
    if cheque_no:
        entry['cheque_no'] = cheque_no
        entry['cheque_date'] = date
    #print(entry)
    j = gui_api_wrapper(Api.api.insert,entry)
    print("Buchungssatz {} erstellt".format(j['name']))
    return j

def get_gl(company_name: str,start_date: str,end_date: str,accounts: list[str],
           voucher_no: str | None = None) -> list[dict[str, Any]]:
    filters: dict[str, Any] = {'company' : company_name,
             'account' : accounts,
             'from_date' : start_date,
             'to_date' : end_date,
             'include_default_book_entries': True,
             'group_by':'Group by Voucher (Consolidated)'}
    if voucher_no:
        filters['voucher_no'] = voucher_no
    try:
        report = Api.api.query_report(report_name='General ledger',
                                      filters=filters)
        return report['result']
    except Exception as e:
        raise e

def gl_total(gl: list[dict[str, Any]]) -> float:
    total = [gle for gle in gl if gle['account'] in ["'Total'","'Summe'"]]
    return total[0]['balance']

def get_gl_total(company_name: str,start_date: str,end_date: str,accounts: list[str],
                 voucher_no: str | None = None) -> float:
    return gl_total(get_gl(company_name,start_date,end_date,accounts,voucher_no))

def create_tax_journal_entries(company_name: str,quarter: str) -> None:
    if not company_name in TAX_ACCOUNTS:
        print("Keine Steuerkonten für {} bekannt".format(company_name))
        return
    tax_accounts = TAX_ACCOUNTS[company_name]
    this_company = company.Company.companies_by_name[company_name]
    base_title = 'USt-Anmeldung {}'.format(quarter)
    tax_pay_account = tax_accounts['tax_pay_account']
    start_date,end_date = utils.quarter_to_dates(quarter)
    for pre_tax_account in tax_accounts['pre_tax_accounts']:
        pre_tax = get_gl_total(company_name,start_date,end_date,[pre_tax_account])
        if abs(pre_tax)>1e-06:
            journal_entry(this_company,tax_pay_account,pre_tax_account,
                          pre_tax,0,base_title+" Vorsteuer","",end_date)
        else:
            print("Keine Vorsteuer zu buchen")
    for tax_account in tax_accounts['tax_accounts']:
        tax = -get_gl_total(company_name,start_date,end_date,[tax_account])
        if abs(tax)>1e-06:
            journal_entry(this_company,tax_account,tax_pay_account,tax,0,
                          base_title+" Verkaufssteuer","",end_date)
        else:
            print("Keine Umsatzsteuer zu buchen")

def create_income_dist_journal_entries(company_name: str,quarter: str) -> list[dict[str, Any]] | None:
    if not company_name in INCOME_DIST_ACCOUNTS:
        print("Keine Umverteilungskonten für {} bekannt".format(company_name))
        return None
    this_company = company.Company.companies_by_name[company_name]
    start_date,end_date = utils.quarter_to_dates(quarter)
    def get_gl_total_acc(account: str) -> float:
        return get_gl_total(company_name,start_date,end_date,[account])
    dist_accounts = INCOME_DIST_ACCOUNTS[company_name]
    expense_accs = dist_accounts['expense']
    income_accs = dist_accounts['income']
    tax_accs = dist_accounts['tax']
    expenses = {tax: get_gl_total_acc(acc) for tax, acc in expense_accs.items()}
    total_expenses = sum(expenses.values())
    rel_expenses = {tax: exp/total_expenses for tax, exp in expenses.items()}
    #print("expenses: ",expenses)
    #print("total_expenses: ",total_expenses)
    #print("rel_expenses: ",rel_expenses)
    base_title = 'Aufteilung nach Steuersätzen {}'.format(quarter)
    descr = "Relative Aufteilung nach Steuersätzen der Ausgaben\n"
    for tax, rel_exp in rel_expenses.items():
      descr += "{}% USt: {:.4f}% Anteil\n".format(tax,rel_exp*100)
    print(descr)
    entries: list[dict[str, Any]] = []
    for accs in income_accs:
        unclear = -get_gl_total_acc(accs['unclear'])
        for tax, rel_exp in rel_expenses.items():
            if abs(unclear)>1e-06:
                net_amount = round(rel_exp*unclear/(1+tax/100),2)
                tax_amount = round(rel_exp*unclear-net_amount,2)
                entries.append(journal_entry(this_company,accs['unclear'],
                                             accs[tax],net_amount,0,
                                             base_title,descr,end_date))
                entries.append(journal_entry(this_company,accs['unclear'],
                                             tax_accs[tax],
                                             tax_amount,0,
                                             base_title,descr,end_date))
    return entries

def create_advance_payment_journal_entry(payment_entry: str,tax_rate: float,revert: bool=False) -> None:
    print("Erstelle {}buchungssatz für {}".format("Rück" if revert else "Um",
                                                  payment_entry))
    pe = Api.api.get_doc('Payment Entry',payment_entry)
    amount = pe['paid_amount']
    company_name = pe['company']
    this_company = company.Company.companies_by_name[company_name]
    party_type = pe['party_type']
    party = pe['party']
    tax_factor = tax_rate/100.0
    tax_amount = round(amount/(1+tax_factor)*tax_factor,2)
    net_amount = amount - tax_amount
    if pe['payment_type'] == 'Receive':
        tax_ind = 'tax_accounts'
        accs = RECEIVABLE_ACCOUNTS
        book_from = 'Forderung'
        book_to = 'Verbindlichkeit'
    else:
        tax_ind = 'pre_tax_accounts'
        accs = PAYABLE_ACCOUNTS
        book_from = 'Verbindlichkeit'
        book_to = 'Forderung'
        net_amount = -net_amount
        tax_amount = -tax_amount
    tax_account = TAX_ACCOUNTS[company_name][tax_ind][0]
                                           #fixme: choose the right one
    payable_advance = accs[company_name]['advance']
    payable_post = accs[company_name]['post']
    if revert:
        net_amount = -net_amount
        tax_amount = -tax_amount
        title = "Rückbuchung Anzahlung {}".format(payment_entry)
        remark = "Rückbuchung der Anzahlung {} von {} und Steuern auf {}.".format(payment_entry,book_to,book_from)
        inv = invoice_for_payment(payment_entry)
        if not inv:
            print("Keine zugehörige Rechnung für Zahlung {} gefunden".format(payment_entry))
            return
        date = inv['posting_date']
        jes = Api.api.get_list('Journal Entry',
                               filters={'cheque_no':payment_entry,
                                        'cheque_date':pe['posting_date'],
                                        'docstatus': ['!=',2]})
        if not jes:
            print("Keine zugehörige Umbuchung für Zahlung {} gefunden".format(payment_entry))
            return
        ref_je: tuple[str, str] | None = (jes[0]['name'],pe['payment_type'])
    else:
        date = pe['posting_date']
        title = "Umbuchung Anzahlung {}".format(payment_entry)
        remark = "Umbuchung der Anzahlung {} von negativer {} auf {} und Steuern. Muss später bei Zahlung der Rechnung wieder zurückgebucht werden.".format(payment_entry,book_from,book_to)
        ref_je = None
    account1 = {'account':payable_post,'party_type':party_type,'party':party}
    account2 = {'account':payable_advance,'party_type':party_type,'party':party}
    jes = Api.api.get_list('Journal Entry',
                           filters={'cheque_no':payment_entry,
                                    'cheque_date':date,
                                    'docstatus': ['!=',2]})
    if jes:
        print("Buchungssatz {} existiert schon".format(jes[0]['name']))
    else:
        journal_entry3(this_company,account1,account2,tax_account,
                       net_amount,tax_amount,title,remark,date,
                       payment_entry,ref_je)

def create_advance_payment_journal_entries(company_name: str,year: int) -> None:
    start_date = str(year)+"-01-01"
    end_date = str(year)+"-12-31"
    pes = Api.api.get_list('Payment Entry',
                           filters={'company':company_name,
                                    'docstatus': 1,
                                    'posting_date':['Between',[start_date,end_date]]},
                           limit_page_length=LIMIT)
    for pe in pes:
        try:
            inv = invoice_for_payment(pe['name'])
            if not inv:
                create_advance_payment_journal_entry(pe['name'],19) #fixme
            elif int(inv['posting_date'][0:4]) > year:
                create_advance_payment_journal_entry(pe['name'],19) #fixme
                create_advance_payment_journal_entry(pe['name'],19,True) #fixme
        except:
            pass

def income(company_name: str,start_date: str,end_date: str) -> dict[float, float]:
    income: dict[float, float] = {}
    if not company_name in INCOME_ACCOUNTS:
        print("Keine Ertragskonten für {} bekannt".format(company_name))
    for vat, accounts in INCOME_ACCOUNTS.get(company_name,{}).items():
        income[vat] = -get_gl_total(company_name,start_date,end_date,accounts)
    return income

def pretax(company_name: str,start_date: str,end_date: str) -> float:
    if not company_name in TAX_ACCOUNTS:
        print("Keine Steuerkonten für {} bekannt".format(company_name))
        return 0.0
    accounts = TAX_ACCOUNTS[company_name]['pre_tax_accounts']
    if not accounts:
        return 0.0
    gl = get_gl(company_name,start_date,end_date,accounts)
    # The transfer onto 1780 at the quarter end (vat_catchup.py, create_tax_journal_entries) empties
    # the input tax accounts; counted, it would leave only what was booked after the transfer.
    transfers = vat_transfers(company_name,start_date,end_date)
    return gl_total(gl) - sum(gle['debit']-gle['credit'] for gle in gl if gle.get('voucher_no') in transfers)

def vat_transfers(company_name: str,start_date: str,end_date: str) -> set[str]:
    """Journal entries posting to the advance payment account: the quarterly transfers and the
    tax office's payments. Only the transfers also touch the input tax accounts."""
    tax_pay_account = TAX_ACCOUNTS[company_name]['tax_pay_account']
    if not tax_pay_account:
        return set()
    return {gle['voucher_no'] for gle in get_gl(company_name,start_date,end_date,[tax_pay_account])
            if gle.get('voucher_type') == 'Journal Entry'}

def pretax_details(company_name: str,start_date: str,end_date: str) -> list[tuple[str, str, float]]:
    accounts = TAX_ACCOUNTS[company_name]['pre_tax_accounts']
    gl: list[Any] = get_gl(company_name,start_date,end_date,accounts)
    gl = [(gle['voucher_no'],gle['account'],gle['debit']-gle['credit']) \
           for gle in gl if gle.get('voucher_type') == 'Purchase Invoice']
    return gl

def save_pretax_details(company_name: str,quarter: str) -> str:
    start_date,end_date = utils.quarter_to_dates(quarter)
    suffix = "-{}-{}".format(company_name.replace(" ","_"),quarter)
    dir = "Vorsteuer"+suffix
    os.makedirs(dir,exist_ok=True)
    with open("{}/EK-Rechnungen{}.csv".format(dir,suffix), mode='w') as csv_file:
        writer = csv.writer(csv_file,delimiter=";")
        writer.writerow(["Rechnungsnr.","Steuersatz","Vorsteuer"])
        tax_sum: float = 0
        for (inv_name,acc,tax) in pretax_details(company_name,start_date,end_date):
            print(".",end="",flush=True)
            tax_rate = acc.split("%")[0].split()[-1]
            pretty_inv_name = inv_name.replace(" ","_")
            writer.writerow([pretty_inv_name,tax_rate,str(tax).replace(".",",")])
            tax_sum += tax
            inv = Api.api.get_doc("Purchase Invoice",inv_name)
            pdf = Api.api.get_file(inv['supplier_invoice'])
            with open(dir + "/" + pretty_inv_name + ".pdf", 'wb') as f:
                f.write(pdf)
        writer.writerow(["Summe","",str(tax_sum).replace(".",",")])
        print()
    return dir    

def vat_declaration(company_name: str,quarter: str) -> None:
    start_date,end_date = utils.quarter_to_dates(quarter)
    cs = company.Company.descendants_by_name(company_name)
    incomes: dict[str, Any] = { c : income(c,start_date,end_date) for c in cs }
    incomes['Summe'] = utils.sum_dict(incomes)
    print("Umsätze")
    utils.print_dict2(incomes)
    pretaxes: dict[str, float] = { c : pretax(c,start_date,end_date) for c in cs }
    pretaxes['Summe'] = sum(pretaxes.values())
    print("\nVorsteuer")
    utils.print_dict(pretaxes)

def save_purchase_invoices(company_name: str,account: str) -> str:
    start_date,end_date = report.get_dates()
    start_date_str = start_date.strftime('%Y-%m-%d')
    end_date_str = end_date.strftime('%Y-%m-%d')
    suffix = "-{}-{}-{}".format(company_name.replace(" ","_"),start_date.year,account[:5].strip())
    dir = "EK-Rechnungen"+suffix
    os.makedirs(dir,exist_ok=True)
    gles = get_gl(company_name,start_date_str,end_date_str,[account])
    for gle in gles:
        if gle.get('voucher_type') != 'Purchase Invoice':
            continue
        inv_name = gle['voucher_no']
        pretty_inv_name = inv_name.replace(" ","_")
        try:
            print(inv_name,end=" ")
            inv = Api.api.get_doc("Purchase Invoice",inv_name)
            inv_file = inv['supplier_invoice']
            print("Hole {}".format(inv_file))
            pdf = Api.api.get_file(inv_file)
            with open(dir + "/" + pretty_inv_name + ".pdf", 'wb') as f:
                f.write(pdf)
        except Exception as e:
            print(e)
    print("Expoertiert nach {}".format(dir))
    return dir    
    

import sys

from zeep import Client
from lxml import etree
from datetime import datetime, timedelta
from decimal import Decimal
import pandas as pd

client = Client('http://www.mnb.hu/arfolyamok.asmx?wsdl')


def mnb_client_handler(datum, currency='EUR', mnb_client=client, max_number_of_attempts=10):
    for _ in range(max_number_of_attempts):
        # sikítani fog és elhasal, és minden későbbi hívásban elhasaltatja magát, ha rákérsz egy hétvégére v ünnepnapra
        try:
            # https://www.mnb.hu/letoltes/aktualis-es-a-regebbi-arfolyamok-webszolgaltatasanak-dokumentacioja-1.pdf
            # https://github.com/belidzs/mnb/blob/master/mnb.py
            result = mnb_client.service.GetExchangeRates(datum, datum, currency)
            root = etree.fromstring(result)
            arfolyam = Decimal(root[0][0].text.replace(',', '.'))
            return arfolyam
        except IndexError:
            # unnepnap vagy hetvege, visszamegyunk egy napot
            datum = datum - timedelta(days = 1)
    return None

if len(sys.argv) < 2:
    print("Usage: python main.py <csv_filename>")
    sys.exit(1)


csv_filename = sys.argv[1]

all_transactions = pd.read_csv(csv_filename)
all_transactions['Time'] = pd.to_datetime(all_transactions['Time'], format = 'mixed').dt.date

# only sells
subset1 = all_transactions[all_transactions['Action'] == 'Market sell'][['Time', 'Result']]
subset1['Arfolyam'] = subset1['Time'].apply(mnb_client_handler)
subset1['PnL'] = subset1.apply(lambda row: (Decimal(row['Result']) * row['Arfolyam']).quantize(Decimal('0.01')),
                               axis = 1)

print(subset1)

subset2 = all_transactions[all_transactions['Currency conversion fee'].notna()][
    ['Time', 'Currency conversion fee', 'Currency (Currency conversion fee)']]

subset2['PnL'] = subset2.apply(lambda row:
                               (Decimal(row['Currency conversion fee']) * mnb_client_handler(row['Time'])
                                if row['Currency (Currency conversion fee)'] == 'EUR'
                                else Decimal(row['Currency conversion fee'])).quantize(Decimal('0.01')),
                               axis = 1)

# print subset2, force print all width, don't truncate with ...
pd.set_option('display.width', None)
print(subset2)



final_sum = subset1['PnL'].sum() + subset2['PnL'].sum()
print(final_sum)








# in all_transactions, summarize 'Total' where 'Action' = 'Interest on cash' and 'Currency (Total)' = 'HUF'
interest_on_cash_HUF = all_transactions[(all_transactions['Action'] == 'Interest on cash') & (all_transactions['Currency (Total)'] == 'HUF')]
interest_on_cash_HUF_sum = Decimal(interest_on_cash_HUF['Total'].sum())
print(interest_on_cash_HUF_sum)

interest_on_cash_EUR = all_transactions[(all_transactions['Action'] == 'Interest on cash') & (all_transactions['Currency (Total)'] == 'EUR')]
interest_on_cash_EUR['Arfolyam'] = interest_on_cash_EUR['Time'].apply(mnb_client_handler)
interest_on_cash_EUR['PnL'] = interest_on_cash_EUR.apply(lambda row: (Decimal(row['Total']) * row['Arfolyam']).quantize(Decimal('0.01')), axis = 1)
interest_on_cash_EUR_converted_to_HUF_sum = interest_on_cash_EUR['PnL'].sum()
print(interest_on_cash_EUR_converted_to_HUF_sum)




lending_interest = all_transactions[all_transactions['Action'] == 'Lending interest'].copy()
lending_interest['Arfolyam'] = lending_interest['Time'].apply(mnb_client_handler)
if not lending_interest.empty:
    lending_interest['Total_HUF'] = lending_interest.apply(lambda row: (Decimal(row['Total']) * row['Arfolyam']).quantize(Decimal('0.01')), axis = 1)
else:
    lending_interest['Total_HUF'] = 0
print(lending_interest['Total'].sum())
print(lending_interest['Total_HUF'].sum())















with open('final_sum.txt', 'w') as f:
    f.write(f'ETF: {final_sum}\n')
    f.write(f'Interest on cash total: {interest_on_cash_HUF_sum + interest_on_cash_EUR_converted_to_HUF_sum} \n')
    f.write(f'Lending interest: {lending_interest["Total_HUF"].sum()} \n')

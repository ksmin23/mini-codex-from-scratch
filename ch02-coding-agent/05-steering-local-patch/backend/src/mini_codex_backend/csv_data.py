"""Bounded educational CSV schema and a deterministic fixture aggregation oracle."""
import csv
import io
import re
from datetime import date
from decimal import Decimal

CSV_OUTPUT='/workspace/outputs/monthly-summary.csv'
SALES='date,category,amount\n2026-01-05,교육,1200.50\n2026-01-20,도서,300.25\n2026-02-03,교육,2000.00\n2026-02-18,환불,-100.00\n2026-03-01,도서,450.75\n2026-03-15,교육,549.25\n'

def rows(text,summary=False):
    from .service import RequestError
    try:
        data=list(csv.reader(io.StringIO(text.removeprefix('\ufeff'),newline=''),strict=True))
        header=['month','total_amount'] if summary else ['date','category','amount']
        max_rows=6144 if summary else 2048
        if not 2<=len(data)<=max_rows+1 or data[0]!=header:raise ValueError()
        seen=set()
        for row in data[1:]:
            if len(row)!=len(header):raise ValueError()
            date.fromisoformat(row[0]+'-01' if summary else row[0])
            if not re.fullmatch(r'\d{4}-\d{2}' if summary else r'\d{4}-\d{2}-\d{2}',row[0]):raise ValueError()
            if not re.fullmatch(r'[+-]?\d{1,'+('16' if summary else '12')+r'}(?:\.\d{1,2})?',row[-1]):raise ValueError()
            if summary:
                if row[0] in seen:raise ValueError()
                seen.add(row[0])
            elif not row[1].strip() or len(row[1])>120:raise ValueError()
        return data
    except (ValueError,csv.Error,OverflowError):raise RequestError(422,'artifactInvalid' if summary else 'invalidCsv') from None

def aggregate(text):
    totals={}
    for source in ([text] if isinstance(text,str) else text):
        for day,_,amount in rows(source)[1:]:totals[day[:7]]=totals.get(day[:7],Decimal(0))+Decimal(amount)
    output=io.StringIO(newline='');writer=csv.writer(output,lineterminator='\n');writer.writerow(['month','total_amount'])
    writer.writerows((month,f'{amount:.2f}')for month,amount in sorted(totals.items()))
    return output.getvalue()

def preview(text):
    data=rows(text,summary=True)
    return {'columns':data[0],'rows':data[1:101],'row_count':len(data)-1,'truncated':len(data)>101}

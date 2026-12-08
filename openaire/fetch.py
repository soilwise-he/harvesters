# script ingests all records with a keyword soil from openaire
# filtered by month (env.DATEFROM), default this month

import requests, calendar
from datetime import datetime
from requests.exceptions import HTTPError
from dotenv import load_dotenv
import sys,time,hashlib,os,json,re
sys.path.append('utils')
from database import insQry, dbQuery, hasSource, dbInit
from utils import doi_from_url, pid_typem wrap_refs_as_inst
# Load environment variables from .env file
load_dotenv()

label = 'OPENAIRE'
iurl = 'https://api.openaire.eu/graph/v2/researchProducts'
headers = { "User-Agent": "Soilwise Harvest v0.2" }
# add source if it does not exist
hasSource(label,iurl,'',label)

first_day_current_month = datetime.today().replace(day=1).strftime("%Y-%m-%d")

pubdate = os.environ.get("DATEFROM",first_day_current_month)
pd = datetime.strptime(pubdate, "%Y-%m-%d")
first_weekday, days_in_month = calendar.monthrange(pd.year, pd.month)
pubto = pubdate[:-2] + str(days_in_month)

dbconn = dbInit()
with dbconn.cursor() as cur:

    numFound = 1000 # (initial should be higher then actual number to enter loop)
    page = 1
    pageSize = 25
    while numFound > (page) * pageSize:   
        # url=iurl+'?pid=10.5281/zenodo.14923789' 
        url=iurl+'?subjects=soil&pageSize=' + str(pageSize) + '&page=' + str(page) + '&fromPublicationDate=' + pubdate + '&toPublicationDate=' + pubto
        print(url)
        jsonResponse = None
        try:
            response = requests.get(url)
            response.raise_for_status()
            # access JSOn content
            jsonResponse = response.json()
        except HTTPError as http_err:
            print(f'HTTP error occurred: {http_err}')
        except Exception as err:
            print(f'Other error occurred: {err}')

        if jsonResponse:
            matches = jsonResponse.get('results',[])
            print('results:',len(matches))
            if len(matches) > 0:
                page = page+1
            header = jsonResponse.get('header',{})
            numFound = header.get('numFound', 0)
            print('- Page',page, 'nr of records', len(matches)+pageSize*(page-1) ,'/', numFound)
            page = header.get('page',page) + 1
            for m in matches:
                d = m.get('dateOfCollection','')
                title = m.get('mainTitle',{})
                if isinstance(title, list): # multilingual
                    for t2 in title:
                        if t2 not in [None,'']: 
                            title = t2
                            break
                
                # remove html from title
                if title not in [None,'']:
                    title = re.sub('<[^<]+?>', '', title )

                pid = None
                pids = m.get('pids',[])
                if not isinstance(pids, list):
                    pids = [pids]
                for p in pids:
                    if isinstance(p, dict):
                        if p.get('scheme','') =='doi':
                            pid = p.get('value')
                            break                            
                if not pid:
                    oids = m.get('originalIds')
                    if isinstance(oids, list) and len(oids) > 0:
                        oids = oids[0]
                    pid = oids

                if pid:
                    m['id'] = pid
                else:
                    pid = m.get('id','')        
                
                # funder EC -> grantnr
                grant = ''
                for p in (m.get('projects') or []):
                    if p.get('funder') == 'European Commission':
                        grant = p.get('code')
                        break

                if pid:
                    ruri = str(pid)
                    signposting = wrap_refs_as_inst(doi_from_url(pid))
                    if signposting:
                        m.setdefault('instances',[]).append(signposting)
                    hashcode = hashlib.md5(json.dumps(m).encode("utf-8")).hexdigest() # get unique hash for json
                    values = { 'identifier': doi_from_url(pid),
                                'identifiertype': pid_type(doi_from_url(pid)),
                                'uri': ruri,
                                'title': title,
                                'resulttype': 'openaire',
                                'resultobject': json.dumps(m),
                                'doimetadata': json.dumps(m),
                                'hash':hashcode,
                                'project': grant,
                                'source':label,
                                'itemtype':m.get('type','') }         

                    try:
                        insQry('harvest.items',values,cur)        
                    except Exception as e:
                        print(f"Error: {str(e)}")    
                    
            # at end of every project, commit to database
            dbconn.commit()   
        else:
            numFound = 0 # try again next time

dbconn.close()


# insert doi into graph with source openaire


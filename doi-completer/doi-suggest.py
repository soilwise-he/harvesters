import requests
from requests.exceptions import HTTPError
from dotenv import load_dotenv
import sys,time,hashlib,os,json,re
sys.path.append('utils')
from database import dbQuery, dbInit, insQry
from utils import doi_from_url, pid_type,pid_from_url,is_doi,md_from_doi
# Load environment variables from .env file
load_dotenv()

OAurl = 'https://api.openaire.eu/graph/v2/researchProducts'

# todo: run doi completer for a single source only

# get doi metadata, prevent failed
# doi is either 10.xxx/yyy.zzz or https://doi.org/10.xxx/yyy.zzz
recs = dbQuery('''
    SELECT doi as id, 'https://doi.org/'||doi as uri FROM harvest.doi_suggest 
    WHERE confirmed = True 
    AND doi not in (select identifier from harvest.items)''')

print(f'Parse {len(recs)} suggested dois')

dbconn = dbInit()
with dbconn.cursor() as cur:

    # for each record, get openaire doi's    

    for i, rec in enumerate(recs, start=1):
        if i % 20 == 0:
            dbconn.commit() 

        identifier, uri = rec

        hasFound = md_from_doi(identifier)
        
        if hasFound:
            hashcode = hashlib.md5(json.dumps(hasFound).encode("utf-8")).hexdigest() # get unique hash for json
            values = { 'identifier': identifier,
                        'identifiertype': 'doi',
                        'uri': "https://doi.org/" + identifier,
                        'resulttype': 'openaire',
                        'resultobject': json.dumps(hasFound),
                        'doimetadata': json.dumps(hasFound),
                        'hash': hashcode,
                        'source': 'OPENAIRE',
                        'itemtype': hasFound.get('type','') }  
            insQry('harvest.items', values, cur) 
        else:        
            print(f'Failed parsing doi')
            dbQuery(f"update harvest.items set error=%s where hash=%s",(f'Failed parsing doi {identifier}',hash),False) 
        
dbconn.commit()   
dbconn.close()
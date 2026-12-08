import requests
from requests.exceptions import HTTPError
from dotenv import load_dotenv
import sys,time,hashlib,os,json,re, traceback
sys.path.append('utils')
from database import dbQuery, dbInit, insQry
from utils import doi_from_url, pid_type,pid_from_url,is_doi,md_from_doi
# Load environment variables from .env file
load_dotenv()



# todo: run doi completer for a single source only

# get doi metadata, prevent failed
# doi is either 10.xxx/yyy.zzz or https://doi.org/10.xxx/yyy.zzz
recs = dbQuery('''SELECT 
                    regexp_replace(identifier, '^.*?doi.org/', '') AS pid, uri, hash 
                    FROM harvest.vw_unique_harvest_items 
                    where (identifiertype = 'doi' and identifier like '%%/%%')
                    OR (identifiertype = 'uri' and identifier like '%%doi.org%%')
                    and source <> 'OPENAIRE' 
                    and coalesce(error,'') = ''
                    and regexp_replace(identifier, '^.*?doi.org/', '') not in (select identifier from harvest.items where source='OPENAIRE')
               LIMIT 5000''')

# todo: how do we identify if updated record is available in openaire?

print(f'Parse {len(recs)} unparsed dois')

dbconn = dbInit()
with dbconn.cursor() as cur:

    # for each record, get openaire doi's    

    for i, rec in enumerate(recs, start=1):
        if i % 20 == 0:
            dbconn.commit() 

        identifier2, uri, hash = rec
        # make sure doi does not include http (are other pids supported?)
        identifier = pid_from_url(identifier2) 
        # see if valid doi from pattern
        if not is_doi(identifier):
            print('no doi',identifier)
            dbQuery(f"update harvest.items set error=%s where hash=%s",(f'no doi; {identifier}',hash),False) 
            continue
        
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
            dbQuery(f"update harvest.items set error=%s where hash=%s",(f'Failed parsing doi {identifier}{traceback.format_exc()}',hash),False) 
        
dbconn.commit()   
dbconn.close()
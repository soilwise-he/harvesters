# various metadata utils
import hashlib,json,re, requests
from requests.exceptions import HTTPError

def to_schema_org(r, mapping=None):
    if mapping is None:
        mapping =  {
            'title': 'name',
            'abstract': 'description',
            'id': 'identifier',
            'published': 'datePublished',
            'authors': 'creator',
            'author': 'creator',
            'issued': 'datePublished',
            'created': 'dateCreated',
            'modified': 'dateModified',
            'subject': 'keywords'
        }
    for k,v in mapping.items():
        if k == v:
            continue
        elif k in r:
            # if target field exists, append or extend 
            if v in r and r[v] not in [None,'']:
                if isinstance(r[v], list):
                    if isinstance(r[k], list):
                        r[v].extend([f for f in r[k] if f not in [None,'']])
                    elif r[k] not in [None,'']:
                        r[v].append(r[k])
                else:
                    if isinstance(r[k], list):
                        r[v] = [r[v]] + [f for f in r[k] if f not in [None,'']]
                    elif r[k] not in [None,'']:
                        r[v] = [r[v], r[k]]
                r.pop(k) # clean up k
            else:
                r[v] = r.pop(k) 
    if not '@context' in r:
        r['@context'] = "https://schema.org"
    if not '@type' in r:
        r['@type'] = 'CreativeWork'
    r['identifier'] = doi_from_url(r.get('identifier', 
                                    r.get('@id', 
                                     r.get('url',
                                      hashlib.md5(json.dumps(r).encode("utf-8")).hexdigest()))), 
                                    r.get('@id', r.get('url','')))
    if '@id' not in r:
        r['@id'] = r.get('url',r.get('identifier'))

    return r

DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")

def is_doi(value: str) -> bool:
    return bool(DOI_PATTERN.fullmatch(value))

def pid_from_url(uri):
    uri = uri[:-1] if uri.endswith(".") else uri
    return uri.split('doi.org/').pop().split('doi:').pop().split(' ')[0]

def url_from_pid(uri):
    # for a given pid, extend it to a url
    if uri.startswith('http'):
        return uri
    elif uri.lower().startswith('ror:'):
        return f'https://ror.org/{uri.split(":").pop()}'
    elif uri.lower().startswith('orcid:'):
        return f'https://orcid.org/{uri.split(":").pop()}'
    elif uri.lower().startswith('doi:'):    
        return f'https://doi.org/{uri.split(":").pop()}'
    elif uri.startswith('10.') and len(uri.split('/')) > 1:
        return f'https://doi.org/{uri}'
    else:
        return ''


def doi_from_url(uri, uri2=""):
    # prefer doi urls
    if not isinstance(uri2, list):
        uri2 = [uri2]
    for u in uri2:
        selected = ['doi.org','doi:','zenodo.org','data.jrc.ec.europa.eu','figshare.com','datadryad.org']
        for s in selected:
            if s in u or s.startswith('10.'):
                uri = u
                break
    try:
        if 'doi.org' in uri:
            return uri.split('?')[0].split('doi.org/').pop().strip()
        elif 'oai-zenodo-org-' in uri:
            id = uri.split('oai-zenodo-org-')[1]
            return '10.5281/zenodo.' + id
        elif 'zenodo.org' in uri:
            parts = uri.split('?')[0].split('/')
            if 'record' in parts:
                idx = parts.index('record')
                if idx + 1 < len(parts):
                    return '10.5281/zenodo.' + parts[idx + 1]
        elif 'doi:' in uri:
            return uri.split('doi:').pop().strip()
        elif 'data.jrc.ec.europa.eu' in uri:
            return uri.split('?')[0].split('/').pop().strip()
        elif 'data.europa.eu/doi/' in uri:
            return uri.split('?')[0].split('doi/').pop().strip()
        elif '/geonetwork' in uri:
            tmp = uri.split('?')[0].split('/').pop().strip()
            if len(tmp) > 5:
                return tmp
        elif 'figshare.com' in uri:
            # remove querystring
            parts = uri('?')[0].split('/')
            if 'articles' in parts:
                idx = parts.index('articles')
                if idx + 2 < len(parts):
                    return '10.6084/m9.figshare.' + parts[idx + 2]
        elif 'datadryad.org' in uri: # should not get here, should be matched by doi: (https://datadryad.org/dataset/doi:10.5061/dryad.qfttdz0qv)
            parts = uri('?')[0].split('/')
            if 'dataset' in parts:
                idx = parts.index('dataset')
                if idx + 1 < len(parts):
                    return '10.5061/dryad.' + parts[idx + 1]
        elif uri.startswith('http://data.europa.eu/88u/dataset/'):
            return uri.split('dataset/').pop()
    except Exception:
        None
    return uri

def pid_type(id1, resolve=False):
    if id1.startswith('10.') and len(id1.split('/')) > 1 and len(id1.split('/')[0].split('.')) == 2:
        if resolve: # could try a resolve of the doi... slow...
            None
        return 'doi'
    elif id1.startswith('http'):
        return 'uri'
    else:
        return 'uuid'

OAurl = 'https://api.openaire.eu/graph/v3/research-products'

def md_from_doi(identifier):
    # fetch md for a doi, first openaire, then 
    err2 = None
    hasFound = None
    headers = { 
        "User-Agent": "Soilwise Harvest v0.1", 
        "Accept": "application/json" }
    url = OAurl+'?pid='+identifier  # in openaire v4 this will change
    jsonResponse = None
    try:
        response = requests.get(url)
        response.raise_for_status()
        jsonResponse = response.json()
    except HTTPError as http_err:
        print(f'HTTP error occurred: {http_err}')
    except Exception as err:
        print(f'Other error occurred: {err}')
    if jsonResponse:
        matches = jsonResponse.get('results',[])
        header = jsonResponse.get('header',{})
        numFound = header.get('numFound',0)
        if numFound > 0:
            for m in matches:
                hasFound = m
                break
        
    if not hasFound:
        print('Try doi registry for',identifier)
        headers['Accept'] = 'application/citeproc+json'    
        uri2 = "https://dx.doi.org/" + identifier  

        try:
            response = requests.get(uri2, headers=headers, timeout=3)
            response.raise_for_status()
            hasFound = response.json()
        except HTTPError as http_err:
            err2 = str(http_err)
        except Exception as err:
            err2 = str(err)
    
    return hasFound
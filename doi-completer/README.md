# Doi completer and suggester

## doi completer

set db connection details in environment (.env)

```
python doi-completer/doi-completer.py
``` 

Build on records harvested from repositories such as ejp-soil, impact4soil, prepsoil.
For those records ingested from other platforms, but identified by a DOI, this harvester
runs a query to openaire to fetch additional metadata for the record

Suggestion to run daily

## doi suggester

```
python doi-completer/doi-suggest.py
``` 

Users can suggest new records to be included in the catalogue, 
an administrator can approve these records to be included,
this harvester then fetches those records from OpenAire

Suggestion to run weekly, or manually after a round of reviews.
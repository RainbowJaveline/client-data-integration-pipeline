from app import db
from app.cleaning import FIELD_CLEANERS, CleaningError

def _error(row_number , field , error_type , raw , message):
    return {
        "row_number":row_number,
        "field":field,
        "error_type":error_type,
        "raw_value":None if raw is None else str(raw),
        "message":message
        }

def clean_row(row_number, data):
    cleaned = {}
    errors = []
    for field,cleaner in FIELD_CLEANERS.items():
        raw = data.get(field)
        try:
            cleaned[field] = cleaner(raw)
        except CleaningError as exc:
            errors.append(_error(row_number,field,exc.error_type,raw,str(exc)))
    return cleaned, errors

def process_rows(rows):
    valid = []
    errors = []
    seen = {}
    rejected = 0
    duplicates = 0
    for item in rows:
        n = item["row_number"]

        if item["error"]:
            rejected+=1
            errors.append(_error(n,None,"parse_error",None,item["error"]))
            continue
        cleaned, row_errors =  clean_row(n, item["data"])
        if row_errors:
            rejected+=1
            errors.extend(row_errors)
            continue
        key = (cleaned["order_id"], cleaned["sku"])
        if key in seen:
            duplicates+=1
            errors.append(_error(n,"order_id+sku","duplicate",f"{key[0]}|{key[1]}",f"duplicate of row {seen[key]}"))
            continue
        
        seen[key] = n
        valid.append(cleaned)

    stats = {
        "total" : len(rows),
        "loaded": len(valid),
        "rejected": rejected,
        "duplicates": duplicates
    }
    return valid, errors, stats

def run(filename,file_type,rows):
    valid , errors , stats = process_rows(rows)
    upload_id = db.save_upload(filename, file_type, valid , errors , stats)
    return {"upload_id": upload_id, **stats}
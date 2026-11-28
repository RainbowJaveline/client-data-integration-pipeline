import io 
import csv
import json

REQUIRED_COLUMNS = {"order_id","sku"}


def read_csv(text):
    reader = csv.reader(io.StringIO(text))
    header = next(reader , None)
    if header is None:
            raise ValueError("File is not Readable")
    header = [h.strip().lower() for h in header]
    missing = REQUIRED_COLUMNS - set(header)
    if missing:
          raise ValueError(f"Missing required column(s) : {', '.join(sorted(missing))}")
    rows = []
    row_number = 0
    try:
        for cells in reader:
              if not any(c.strip() for c in cells):
                    continue
              row_number+= 1
              if len(cells) != len(header):
                    rows.append({
                          "row_number" : row_number,
                          "data" : None,
                          "error" : f"expected {len(header)} columns, found {len(cells)}"
                    })
              else:
                    rows.append({
                          "row_number":row_number,
                          "data":dict(zip(header,cells)),
                          "error": None,
                    })
    except csv.Error as exc:
          raise ValueError(f"Malformed CSV near row {row_number + 1}: {exc}")
    return rows


def read_json(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON: {exc}")
    if not isinstance(data, list):
        raise ValueError("JSON must be a list of order objects")

    rows = []
    for i, item in enumerate(data, start=1):
        if isinstance(item, dict):
            clean_keys = {str(k).strip().lower(): v for k, v in item.items()}
            rows.append({"row_number": i, "data": clean_keys, "error": None})
        else:
            rows.append({"row_number": i, "data": None, "error": "row is not a JSON object"})
    return rows
                  

    
    
import pandas as pd
from datetime import datetime
from config.config import (
    DATE_FORMATS, OUTPUT_DATE_FORMAT
)

def format_date_value(value):
    """
    Format various date inputs into a standardized YYYY/MM/DD format.
    
    Args:
        value: Date value in various formats (string, datetime, timestamp, etc.)
        
    Returns:
        str: Formatted date string or original value if not a date
    """
    if pd.isna(value) or value == "" or value is None:
        return ""
        
    try:
        # Handle pandas Timestamp and datetime objects
        if isinstance(value, (pd.Timestamp, datetime)):
            return value.strftime(OUTPUT_DATE_FORMAT)
            
        # Handle string dates
        if isinstance(value, str):
            for fmt in DATE_FORMATS:
                try:
                    parsed_date = datetime.strptime(str(value).strip(), fmt)
                    return parsed_date.strftime(OUTPUT_DATE_FORMAT)
                except ValueError:
                    continue
                    
        # Handle numeric dates (Excel serial dates)
        if isinstance(value, (int, float)):
            try:
                parsed_date = pd.to_datetime(value, origin='1899-12-30', unit='D')
                return parsed_date.strftime(OUTPUT_DATE_FORMAT)
            except:
                pass
                
    except Exception:
        pass
        
    return str(value) 
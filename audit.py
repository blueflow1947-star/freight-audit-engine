import pandas as pd
import json
import logging
import os
from datetime import datetime
from pydantic import BaseModel
import google.generativeai as genai

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class InvoiceItem(BaseModel):
    Item_ID: str
    Amount_billed: float
    Unit_billed: str
    Category: str

class DocumentProcessor:
    def __init__(self, api_key):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-1.5-flash')

    def process_pdf(self, file_object, original_name):
        try:
            # Save Streamlit's uploaded file to a temporary local file for Gemini to upload
            temp_path = f"temp_{original_name}"
            with open(temp_path, "wb") as f:
                f.write(file_object.getbuffer())
            
            # Upload to Gemini
            myfile = genai.upload_file(temp_path)
            prompt = "Extract all line items from this invoice into a JSON list with keys: Item_ID, Amount_billed, Unit_billed, Category."
            response = self.model.generate_content([prompt, myfile])
            
            # Clean up the temporary file
            if os.path.exists(temp_path):
                os.remove(temp_path)
            
            # Parse and validate JSON
            clean_json = response.text.replace('```json', '').replace('```', '').strip()
            data = json.loads(clean_json)
            validated_data = [InvoiceItem(**item).model_dump() for item in data]
            
            return {"status": "success", "data": validated_data}
        except Exception as e:
            return {"status": "error", "message": str(e)}

class AuditEngine:
    def __init__(self, rates_file):
        # Accepts file path or file-like object from Streamlit
        self.rates = pd.read_csv(rates_file)
        self.rates['Item_ID'] = self.rates['Item_ID'].astype(str)

    def run(self, pdf_file, original_name, api_key):
        processor = DocumentProcessor(api_key)
        result = processor.process_pdf(pdf_file, original_name)

        if result["status"] == "error":
            logging.error(f"Audit skipped for {original_name}: {result['message']}")
            return {"status": "error", "message": result["message"]}

        invoices = pd.DataFrame(result["data"])
        
        # Clean data keys
        invoices['Item_ID'] = invoices['Item_ID'].astype(str).str.replace('INV-', '', regex=False)
        
        # Merge datasets (Using outer join to flag missing contract rates as well)
        merged = pd.merge(invoices, self.rates, on=['Item_ID', 'Category'], how='left', suffixes=('_billed', '_contracted'))
        
        # Fill missing contract elements gracefully
        merged['Amount_contracted'] = merged['Amount_contracted'].fillna(0)
        merged['Difference'] = merged['Amount_billed'] - merged['Amount_contracted']
        
        # Build Audit Trail Metadata
        merged['Audit_Timestamp'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        merged['Rule_Triggered'] = 'No Deviation'
        merged.loc[merged['Unit_billed'] != merged['Unit_contracted'], 'Rule_Triggered'] = 'Unit Mismatch'
        merged.loc[abs(merged['Difference']) > 5.00, 'Rule_Triggered'] = 'Price Variance'
        
        # Confidence Score
        merged['Audit_Confidence'] = merged['Rule_Triggered'].apply(lambda x: 0.8 if x == 'Unit Mismatch' else 1.0)
        
        # Ensure output directories exist
        os.makedirs("reports", exist_ok=True)
        output_file = "reports/Audit_Result.xlsx"
        merged.to_excel(output_file, index=False)
        
        return {"status": "success", "file": output_file, "data": merged}

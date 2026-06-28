import streamlit as st
import pandas as pd
import os
from audit import AuditEngine

st.set_page_config(page_title="Freight Audit Pro", layout="wide")

st.title("Freight Audit Engine")
st.markdown("Upload your structural documents to identify billing anomalies immediately.")

# Configuration inputs
api_key = st.sidebar.text_input("Gemini API Key", type="password")
uploaded_invoices = st.file_uploader("Upload Invoice (PDF)", type=["pdf"])
uploaded_rates = st.file_uploader("Upload Contract Rates (CSV)", type=["csv"])

if st.button("Run Audit"):
    if uploaded_invoices and uploaded_rates and api_key:
        with st.spinner("Analyzing documents via Gemini AI..."):
            engine = AuditEngine(uploaded_rates)
            result = engine.run(uploaded_invoices, uploaded_invoices.name, api_key)
            
            if result and result["status"] == "success":
                st.success("Audit Completed Successfully!")
                df = result["data"]
                
                # Metrics Summary Row
                anomalies = df[df['Difference'] != 0]
                total_savings = anomalies['Difference'].sum()
                
                col1, col2, col3 = st.columns(3)
                col1.metric("Total Line Items Audited", len(df))
                col2.metric("Anomalies Found", len(anomalies))
                col3.metric("Potential Recovery Amount", f"₹{total_savings:,.2f}")
                
                # Display Interactive Table
                st.subheader("Detailed Discrepancy Log")
                st.dataframe(df)
                
                # Charts
                if not anomalies.empty and 'Carrier' in df.columns:
                    st.subheader("Overcharges Grouped by Carrier")
                    chart_data = anomalies.groupby("Carrier")["Difference"].sum()
                    st.bar_chart(chart_data)
                    
                # Enable Download to Local Machine
                with open(result["file"], "rb") as file:
                    st.download_button(
                        label="📥 Download Audit Excel Report",
                        data=file,
                        file_name="Freight_Audit_Report.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )
            else:
                st.error(f"Audit could not be processed: {result.get('message', 'Unknown Error')}")
    else:
        st.warning("Please configure your API key and upload both mandatory data files before proceeding.")
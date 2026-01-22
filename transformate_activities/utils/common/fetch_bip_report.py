import os
import base64
import requests
import pandas as pd
import xml.etree.ElementTree as ET
from datetime import datetime
from common_lib.utils.logger import setup_logger

from config.config import (
    WSDL_URL_SUFFIX,
    RECON_REPORT_PARAMS,
    TARGET_REPORT_PATH,
    RECON_REPORT_COLUMNS_MAP
)


def fetch_uploaded_data(params, module_name=None, fusion_config=None):
    """Fetch target report data using SOAP API and parse XML output into DataFrame"""
    try:
        logger = setup_logger(__name__)
        logger.info("Connecting to SOAP API using requests...")

        url = f"{fusion_config.get('base_url')}{WSDL_URL_SUFFIX.replace('?wsdl','')}"
        headers = {"Content-Type": "text/xml; charset=utf-8"}

        # SOAP body
        soap_body = f"""
        <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:rep="http://xmlns.oracle.com/oxp/service/v2">
            <soapenv:Header/>
            <soapenv:Body>
                <rep:runReport>
                    <rep:reportRequest>
                        <rep:reportAbsolutePath>{TARGET_REPORT_PATH.get(module_name)}</rep:reportAbsolutePath>
                        <rep:sizeOfDataChunkDownload>-1</rep:sizeOfDataChunkDownload>
                        <rep:byPassCache>true</rep:byPassCache>
                        <rep:flattenXML>false</rep:flattenXML>
                        <rep:parameterNameValues>
                            <rep:listOfParamNameValues>
                                <rep:item>
                                    <rep:name>{RECON_REPORT_PARAMS.get(module_name)}</rep:name>
                                    <rep:values>
                                        <rep:item>{params[0]}</rep:item>
                                    </rep:values>
                                </rep:item>
                            </rep:listOfParamNameValues>
                        </rep:parameterNameValues>
                    </rep:reportRequest>
                    <rep:userID>{fusion_config.get('username')}</rep:userID>
                    <rep:password>{fusion_config.get('password')}</rep:password>
                </rep:runReport>
            </soapenv:Body>
        </soapenv:Envelope>
        """

        response = requests.post(url, data=soap_body, headers=headers)
        if response.status_code != 200:
            logger.error("SOAP Error: HTTP %s %s", response.status_code, response.text)
            return None

        # Parse SOAP response to get <reportBytes>
        root = ET.fromstring(response.content)
        report_bytes = None
        for elem in root.iter():
            if elem.tag.endswith("reportBytes"):
                report_bytes = elem.text
                break

        if not report_bytes:
            logger.error("SOAP Error: reportBytes not found in response")
            logger.error("Full SOAP response: %s", response.text)
            return None
        
        # Base64 decode
        decoded_bytes = base64.b64decode(report_bytes)

        # Parse decoded XML
        report_root = ET.fromstring(decoded_bytes)

        # Convert XML -> DataFrame (rows inside <G_1> or <ROW>)
        data = []
        columns = set()

        # Adjust path depending on XML structure (<G_1> is common in BIP output)
        for row in report_root.findall(".//G_1"):
            row_data = {}
            for col in row:
                row_data[col.tag] = col.text
                columns.add(col.tag)
            data.append(row_data)

        # Fallback: try <ROW> if no <G_1> found
        if not data:
            for row in report_root.findall(".//ROW"):
                row_data = {}
                for col in row:
                    row_data[col.tag] = col.text
                    columns.add(col.tag)
                data.append(row_data)

        target_df = pd.DataFrame(data, columns=sorted(columns)) if data else pd.DataFrame()

        logger.info(
            "Target data fetched: %s records, %s columns", len(target_df), len(target_df.columns)
        )
        logger.info("REPORT file columns: %s", target_df.columns.tolist())
        
        col_map = RECON_REPORT_COLUMNS_MAP[module_name]
        target_df = target_df.rename(columns=col_map)

        return target_df

    except Exception as e:
        logger = setup_logger(__name__)
        logger.error("SOAP Error: %s", str(e))
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    logger = setup_logger(__name__)
    logger.info("Testing fetch_uploaded_data...")

    fusion_config = {
        "base_url": "https://fa-eqje-dev7-saasfademo1.ds-fa.oraclepdemos.com",
        "username": "Harsh.Itkar",
        "password": "Welcome@123",
    }

    target_df = fetch_uploaded_data(
        [str(100001581155501)],
        module_name="CustomerImport",
        fusion_config=fusion_config,
    )

    if target_df is not None and not target_df.empty:
        logger.info("Fetched DataFrame preview: %s", target_df.head())
    else:
        logger.info("Failed to fetch data or no records found.")
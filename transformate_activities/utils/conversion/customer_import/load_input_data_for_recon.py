"""
Excel Reconciliation Report Generator
Auto-aligns columns between Input (merged sheets) and Oracle Report
"""
import pandas as pd
from common_lib.utils.logger import setup_logger


def load_and_merge_input(input_file):
    """Load input file sheets and merge Party+Account+Site"""
    logger = setup_logger(__name__)
    sheets = pd.read_excel(input_file.stream, sheet_name=None)
    logger.info("Loaded input file with %s sheets: %s", len(sheets), list(sheets.keys()))

    party_df = sheets["Party"]
    account_df = sheets["Account"]
    site_df = sheets["Site and Site Use"]
    
    party_df = party_df.add_prefix("Party.")
    account_df = account_df.add_prefix("Account.")
    site_df = site_df.add_prefix("Site and Site Use.")

    # Remove prefix from Party ID and Account ID columns for merging
    party_df = party_df.rename(columns={"Party.Party ID": "Party ID"})
    account_df = account_df.rename(columns={"Account.Party ID": "Party ID", "Account.Account ID": "Account ID"})
    site_df = site_df.rename(columns={"Site and Site Use.Account ID": "Account ID"})

    party_account_df = pd.merge(account_df, party_df, on="Party ID", how="inner")
    final_df = pd.merge(site_df, party_account_df, on="Account ID", how="inner")

    return final_df
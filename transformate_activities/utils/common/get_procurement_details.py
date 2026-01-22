import requests
from requests.auth import HTTPBasicAuth


def _fusion_get(url, fusion_config={}):
    """Helper to GET from Fusion REST API with basic auth."""
    headers = {"Content-Type": "application/json"}
    resp = requests.get(url, headers=headers, auth=HTTPBasicAuth(fusion_config.get('username'), fusion_config.get('password')))
    if resp.status_code != 200:
        raise RuntimeError(f"Fusion API call failed: {resp.text}")
    return resp.json().get("items", [])


def get_buyer_id(buyer_name: str, fusion_config={}) -> str:
    """Fetch BuyerId for given Buyer name."""
    if not buyer_name:
        raise ValueError("Buyer name is required")

    url = f"{fusion_config.get('base_url')}/fscmRestApi/resources/11.13.18.05/procurementAgents?q=Agent='{buyer_name}'"
    items = _fusion_get(url, fusion_config=fusion_config)

    if not items:
        raise LookupError(f"No Buyer found for name: {buyer_name}")

    return items[0].get("AgentId")


def get_business_unit_id(bu_name: str, fusion_config={}) -> str:
    """Fetch BusinessUnitId for given Business Unit name."""
    if not bu_name:
        raise ValueError("Business unit name is required")

    url = f"{fusion_config.get('base_url')}/fscmRestApi/resources/11.13.18.05/finBusinessUnitsLOV?q=BusinessUnitName='{bu_name}'"
    items = _fusion_get(url, fusion_config=fusion_config)

    if not items:
        return {"error": f"No Business Unit found for name: {bu_name}"}

    return items[0].get("BusinessUnitId")


def get_procurement_details(bu_name="US1 Business Unit", buyer_name="Itkar, Harsh", fusion_config={}) -> dict:
    """
    Fetch both Buyer ID and Requester ID by name.
    Returns dict with keys 'buyer_id' and 'requester_id'.
    """

    business_unit_id = get_business_unit_id(bu_name, fusion_config=fusion_config)
    buyer_id = get_buyer_id(buyer_name, fusion_config=fusion_config)

    if not business_unit_id:
        return {"error": "Valid Business unit name is required"}
    if not buyer_id:
        return {"error": "Valid Buyer name is required"}
    
    return {
        "business_unit_id": business_unit_id,
        "buyer_id": buyer_id
    }
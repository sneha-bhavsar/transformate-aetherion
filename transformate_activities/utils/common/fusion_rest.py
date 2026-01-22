import requests
from requests.auth import HTTPBasicAuth

 
def _fusion_get(url, fusion_config={}):
    """Helper to GET from Fusion REST API with basic auth."""
    headers = {"Content-Type": "application/json"}
    resp = requests.get(url, headers=headers, auth=HTTPBasicAuth(fusion_config.get('username'), fusion_config.get('password')))
    return resp


def get_business_unit_id(bu_name: str, fusion_config={}) -> str:
    """Fetch BusinessUnitId for given Business Unit name."""
    if not bu_name:
        raise ValueError("Business unit name is required")

    url = f"{fusion_config.get('base_url')}/fscmRestApi/resources/11.13.18.05/finBusinessUnitsLOV?q=BusinessUnitName='{bu_name}'"

    response = _fusion_get(url, fusion_config=fusion_config)
    if response.status_code != 200:
        return {
            "success": False,
            "error": response.text,
        }
    items = response.json().get('items', [])

    if not items:
        return {
            "success": False,
            "error": f"No Business Unit found for name: {bu_name}"
        }

    return items[0].get("BusinessUnitId")


def get_buyer_id(buyer_name: str, fusion_config={}) -> str:
    """Fetch BuyerId for given Buyer name."""
    if not buyer_name:
        raise ValueError("Buyer name is required")

    url = f"{fusion_config.get('base_url')}/fscmRestApi/resources/11.13.18.05/procurementAgents?q=Agent='{buyer_name}'"
    response = _fusion_get(url, fusion_config=fusion_config)
    if response.status_code != 200:
        return {
            "success": False,
            "error": response.text,
        }
    items = response.json().get('items', [])

    if not items:
        return {
            "success": False,
            "error": f"No Buyer found for name: {buyer_name}",  
        }

    return items[0].get("AgentId")


def test_credentials(fusion_config: dict) -> dict:
    url = f"{fusion_config.get('base_url')}/fscmRestApi/resources/11.13.18.05/erpintegrations"
    response = _fusion_get(url, fusion_config=fusion_config)
    if response == "invalid_url":
        return {
            "success": False,
            "error": "Invalid Instance URL"
        }
    if response.status_code == 401:
        return {
            "success": False,
            "error": "Invalid credentials"
        }
    if response.status_code == 200:
        return {
            "success": True
        }
    return {
        "success": False,
        "error": "Unexpected payload"
    }

if __name__ == "__main__":
    fusion_config = {
        "base_url": "https://fa-eqje-dev7-saasfademo1.ds-fa.oraclepdemos.com",
        "username": "Harsh.Itkar",
        "password": "Welcome@123"
    }
    test_credentials(fusion_config)
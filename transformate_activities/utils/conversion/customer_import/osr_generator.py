"""
Data models for FBDI Customer Data Migration

Contains:
- SequentialOSRGenerator: Generates sequential OSR identifiers
- CustomerHierarchy: Manages customer data hierarchy (parties, accounts, sites)
"""

import time 

class SequentialOSRGenerator:
    """
    Produces sequential OSRs with timestamp-based prefixes
    and fixed numeric suffix formatting.
    
    Example outputs:
      Party OSR   -> P16937381234560000001
      PartySite   -> PS16937381234560000002
    """

    def __init__(self, padding=6):
        """
        Initialize the OSR generator.

        Args:
            padding (int): Number of digits for zero-padding the suffix.
        """
        # Use current timestamp in milliseconds for unique prefix
        timestamp = str(int(time.time() * 1000))
        
        self.base_prefix = {
            "P":  f"P{timestamp}",
            "PS": f"PS{timestamp}",
            "A":  f"A{timestamp}",
            "AS": f"AS{timestamp}",
            "L":  f"L{timestamp}",
            "ASP":f"ASP{timestamp}",
        }
        self.counters = {k: 1 for k in self.base_prefix.keys()}
        self.padding = padding

    def next(self, kind: str) -> str:
        """
        Generate the next OSR for the specified kind.
        
        Args:
            kind (str): Type of OSR to generate (P, PS, A, AS, L, ASP)
            
        Returns:
            str: The generated OSR
        """
        if kind not in self.base_prefix:
            raise ValueError(f"Unknown OSR kind: {kind}")
        
        counter = self.counters[kind]
        self.counters[kind] += 1
        suffix = f"{counter:0{self.padding}d}"
        return f"{self.base_prefix[kind]}{suffix}"

class CustomerHierarchy:
    """
    Manages customer data hierarchy with sequential OSRs and reuse based on source keys.
    
    Stores parties, accounts, and sites with their relationships and provides
    methods to add entities while maintaining referential integrity.
    """
    
    def __init__(self, osr_gen: SequentialOSRGenerator):
        """
        Initialize the customer hierarchy.
        
        Args:
            osr_gen (SequentialOSRGenerator): OSR generator instance
        """
        # Entity storage keyed by OSR for direct traversal when creating CSV rows
        self.parties = {}   # party_osr -> {'data': row, 'party_key': id, 'party_osr': osr}
        self.accounts = {}  # account_osr -> {'data': row, 'account_key': id, 'account_osr': osr, 'party_osr': parent_party_osr}
        self.sites = {}     # site_osr -> {'data': row, 'site_key': id, 'site_osr': osr, 'account_site_osr': osr, 'account_osr': parent, 'party_osr': parent}
        
        # Lookup maps to reuse OSRs deterministically per source id
        self.party_key_to_osr = {}     # party_key -> party_osr
        self.account_key_to_osr = {}   # account_key -> account_osr
        self.site_key_to_osr = {}      # (account_key, site_key) -> site_osr (scoped to account)
        
        self.osr_gen = osr_gen

    def add_party(self, source_row, party_key=None):
        """
        Create or reuse a Party OSR using party_key (source id).
        
        Args:
            source_row: The source data row
            party_key (str, optional): Unique identifier from source system
            
        Returns:
            str: The party OSR (new or existing)
        """
        party_key_val = party_key if party_key else f"__gen_party_{len(self.party_key_to_osr)+1}"
        
        # Return existing OSR if party already exists
        if party_key_val in self.party_key_to_osr:
            return self.party_key_to_osr[party_key_val]

        # Generate new party OSR
        party_osr = self.osr_gen.next("P")
        
        # Store party data
        self.parties[party_osr] = {
            'data': source_row,
            'party_key': party_key_val,
            'party_osr': party_osr
        }
        
        # Store lookup mapping
        self.party_key_to_osr[party_key_val] = party_osr
        return party_osr

    def add_account(self, source_row, parent_party_osr, account_key=None):
        """
        Create or reuse Account OSR using account_key, linked to parent party.
        
        Args:
            source_row: The source data row
            parent_party_osr (str): OSR of the parent party
            account_key (str, optional): Unique identifier from source system
            
        Returns:
            str: The account OSR (new or existing)
        """
        account_key_val = account_key if account_key else f"__gen_account_{len(self.account_key_to_osr)+1}"
        
        # Return existing OSR if account already exists
        if account_key_val in self.account_key_to_osr:
            return self.account_key_to_osr[account_key_val]

        # Generate new account OSR
        account_osr = self.osr_gen.next("A")
        
        # Store account data
        self.accounts[account_osr] = {
            'data': source_row,
            'account_key': account_key_val,
            'account_osr': account_osr,
            'party_osr': parent_party_osr
        }
        
        # Store lookup mapping
        self.account_key_to_osr[account_key_val] = account_osr
        return account_osr

    def add_site(self, source_row, parent_account_osr, site_key=None, location_key=None, purposes=None, site_use_id=None):
        """
        Create or reuse Site OSR with associated PartySite, AccountSite, Location, and Purpose OSRs.
        
        Args:
            source_row: The source data row
            parent_account_osr (str): OSR of the parent account
            site_key (str, optional): Unique identifier from source system
            location_key (str, optional): Location identifier
            purposes (list, optional): List of site purposes
            
        Returns:
            str: The party site OSR (new or existing)
            
        Raises:
            ValueError: If parent account OSR is not found
        """
        # Validate parent account exists
        account_entry = self.accounts.get(parent_account_osr)
        if not account_entry:
            raise ValueError("Parent account OSR not found when adding site.")

        # Prepare site key and lookup
        account_key_val = account_entry.get('account_key')
        site_key_val = site_key if site_key else f"__gen_site_{len(self.site_key_to_osr)+1}"
        site_use_val = site_use_id if site_use_id else "default_use"

        # Use tuple (account_key, site_key) for reuse lookup to allow same site ids under different accounts
        lookup_key = (account_key_val, site_key_val,site_use_val)
        if lookup_key in self.site_key_to_osr:
            return self.site_key_to_osr[lookup_key]

        # Get parent party OSR
        parent_party_osr = account_entry['party_osr']

        # Generate OSRs for site-related entities
        party_site_osr = self.osr_gen.next("PS")
        account_site_osr = self.osr_gen.next("AS")

        # Generate Location OSR if needed
        location_osr = None
        if site_key:
            location_osr = self.osr_gen.next("L")

        # Generate Account Site Purpose OSRs
        asp_osrs = []
        if purposes:
            for purpose in purposes:
                asp_osr = self.osr_gen.next("ASP")
                asp_osrs.append({"purpose": purpose, "asp_osr": asp_osr})

        # Store site entry
        self.sites[party_site_osr] = {
            'data': source_row,
            'site_key': site_key_val,
            'site_use_id': site_use_id,
            'site_osr': party_site_osr,
            'account_site_osr': account_site_osr,
            'account_osr': parent_account_osr,
            'party_osr': parent_party_osr,
            'location_osr': location_osr,
            'purposes': asp_osrs
        }

        # Store lookup mapping for reuse
        self.site_key_to_osr[lookup_key] = party_site_osr
        return party_site_osr

    # Convenience helpers for enumerating final rows
    def all_parties(self):
        """Get all party entries."""
        return list(self.parties.values())

    def all_accounts(self):
        """Get all account entries."""
        return list(self.accounts.values())

    def all_sites(self):
        """Get all site entries."""
        return list(self.sites.values())


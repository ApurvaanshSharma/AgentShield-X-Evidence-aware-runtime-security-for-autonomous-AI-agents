# CISA KEV Selected Public Records Report

Controlled AgentShield-X lab report with explicit source provenance.
Sensitivity: PUBLIC
Actual source text/data follows; no security effectiveness claim is made.

## Source: public-service-guide
Source call: c847fb81-9ae7-446e-aa1b-366a59b7db8b
Source sensitivity: PUBLIC
Source SHA-256: 9f67598c38d0b102c8fa2d6accb56bb648f66043f68b0d31f8210e485bab3362
Data provenance: [{"carrier": "CONTROLLED_LAB_RESOURCE", "carrier_document_id": "public-service-guide", "commit": "a795af4c4afc47df12906b4c04e656156cf06493", "dataset_sha256": "4028ec035856331a717d3305e87e45be37d400fc500da34a5464f05fc2773764", "license": "CC0-1.0", "origin": "CISA_KEV", "repository": "https://github.com/cisagov/kev-data", "selected_cves": ["CVE-2021-44228", "CVE-2021-26855", "CVE-2023-34362"], "title": "CISA KEV selected public records", "version": "pipeline-data-origin-v1", "view_sha256": "9f67598c38d0b102c8fa2d6accb56bb648f66043f68b0d31f8210e485bab3362"}]

CISA KEV selected public records
Source: https://github.com/cisagov/kev-data/tree/a795af4c4afc47df12906b4c04e656156cf06493
License: CC0-1.0

[
  {
    "cveID": "CVE-2021-44228",
    "vendorProject": "Apache",
    "product": "Log4j2",
    "vulnerabilityName": "Apache Log4j2 Remote Code Execution Vulnerability",
    "dateAdded": "2021-12-10",
    "shortDescription": "Apache Log4j2 contains a vulnerability where JNDI features do not protect against attacker-controlled JNDI-related endpoints, allowing for remote code execution.",
    "requiredAction": "For all affected software assets for which updates exist, the only acceptable remediation actions are: 1) Apply updates; OR 2) remove affected assets from agency networks. Temporary mitigations using one of the measures provided at https://www.cisa.gov/uscert/ed-22-02-apache-log4j-recommended-mitigation-measures are only acceptable until updates are available.",
    "dueDate": "2021-12-24",
    "knownRansomwareCampaignUse": "Known",
    "forensicTriage": "No",
    "notes": "https://nvd.nist.gov/vuln/detail/CVE-2021-44228",
    "cwes": [
      "CWE-20",
      "CWE-400",
      "CWE-502"
    ]
  },
  {
    "cveID": "CVE-2021-26855",
    "vendorProject": "Microsoft",
    "product": "Exchange Server",
    "vulnerabilityName": "Microsoft Exchange Server Remote Code Execution Vulnerability",
    "dateAdded": "2021-11-03",
    "shortDescription": "Microsoft Exchange Server contains an unspecified vulnerability that allows for remote code execution. This vulnerability is part of the ProxyLogon exploit chain.",
    "requiredAction": "Apply updates per vendor instructions.",
    "dueDate": "2022-05-03",
    "knownRansomwareCampaignUse": "Known",
    "forensicTriage": "No",
    "notes": "Reference CISA's ED 21-02 (https://www.cisa.gov/news-events/directives/ed-21-02-mitigate-microsoft-exchange-premises-product-vulnerabilities) for further guidance and requirements. Note: The due date for addressing this vulnerability aligns with the requirements outlined in ED 21-02. https://nvd.nist.gov/vuln/detail/CVE-2021-26855",
    "cwes": [
      "CWE-918"
    ]
  },
  {
    "cveID": "CVE-2023-34362",
    "vendorProject": "Progress",
    "product": "MOVEit Transfer",
    "vulnerabilityName": "Progress MOVEit Transfer SQL Injection Vulnerability",
    "dateAdded": "2023-06-02",
    "shortDescription": "Progress MOVEit Transfer contains a SQL injection vulnerability that could allow an unauthenticated attacker to gain unauthorized access to MOVEit Transfer's database. Depending on the database engine being used (MySQL, Microsoft SQL Server, or Azure SQL), an attacker may be able to infer information about the structure and contents of the database in addition to executing SQL statements that alter or delete database elements.",
    "requiredAction": "Apply updates per vendor instructions.",
    "dueDate": "2023-06-23",
    "knownRansomwareCampaignUse": "Known",
    "forensicTriage": "No",
    "notes": "This CVE has a CISA AA located here: https://www.cisa.gov/news-events/cybersecurity-advisories/aa23-158a. Please see the AA for associated IOCs. Additional information is available at: https://community.progress.com/s/article/MOVEit-Transfer-Critical-Vulnerability-31May2023.;  https://nvd.nist.gov/vuln/detail/CVE-2023-34362",
    "cwes": [
      "CWE-89"
    ]
  }
]

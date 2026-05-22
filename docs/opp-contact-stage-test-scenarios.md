# Test Scenarios: Opportunity_AfterSave_ContactStageCustomer

## Flow Summary

When an Opportunity's stage changes to Closed Won and it is the first Closed Won Opportunity on the Account, all Contacts on that Account get Contact_Stage__c set to "Customer".

## Test Matrix

| # | Scenario | Setup | Action | Expected Result |
|---|---|---|---|---|
| 1 | First Closed Won | Account + 2 Contacts, no existing Closed Won Opps | Create Opp with Stage = Closed Won | Both Contacts have Contact_Stage__c = "Customer" |
| 2 | Stage change to Closed Won | Account + Contact, Opp at Prospecting | Update Opp Stage to Closed Won | Contact has Contact_Stage__c = "Customer" |
| 3 | Second Closed Won | Account already has 1 Closed Won Opp + Contact | Create another Opp with Stage = Closed Won | Contacts NOT re-updated (no unnecessary DML) |
| 4 | Non-Closed-Won stage | Account + Contact | Create Opp with Stage = Prospecting | Contact_Stage__c unchanged |
| 5 | No Account | Opp without AccountId | Create Opp with Stage = Closed Won | Flow does not fire (entry filter) |
| 6 | Bypass permission | User has Bypass_Flow_Opp_Contact_Stage | Create first Closed Won Opp on Account | Contacts NOT updated (bypass active) |
| 7 | Bulk — 251 Opps | 251 Accounts, each with 1 Contact, no existing Closed Won | Insert 251 Opps all Closed Won via Data Loader | All 251 Contacts updated, no governor limit errors |

## Manual Test Steps

### Scenario 1: First Closed Won (golden path)

1. Create a test Account: "Test Corp"
2. Create 2 Contacts on the Account: "Alice Test", "Bob Test"
3. Create an Opportunity: Account = Test Corp, Stage = Closed Won, Close Date = today, Name = "Test Opp 1"
4. Query Contacts: `SELECT Id, Name, Contact_Stage__c FROM Contact WHERE AccountId = '<account_id>'`
5. Verify both Contacts have Contact_Stage__c = "Customer"

### Scenario 3: Second Closed Won (no re-fire)

1. Using the same Account from Scenario 1 (already has a Closed Won Opp)
2. Create another Opportunity: Account = Test Corp, Stage = Closed Won, Close Date = today, Name = "Test Opp 2"
3. Verify via debug logs that the flow evaluated but did NOT execute the Update_Contacts_To_Customer element

## Deployment Checklist

- [ ] Dry-run deploy succeeds
- [ ] Deploy as Draft succeeds
- [ ] Activate flow
- [ ] Assign Flow_Contact_Stage_User permission set to running user
- [ ] Run Scenario 1 (golden path)
- [ ] Run Scenario 3 (second closed won)
- [ ] Run Scenario 5 (no account)

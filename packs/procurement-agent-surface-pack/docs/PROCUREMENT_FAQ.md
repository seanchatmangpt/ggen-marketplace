# Procurement FAQ

Standing: UNVERIFIED

Projected from the pack ontology. Only answers whose source is a receipt IRI or a Turtle subject IRI
appear here; every claim is backed by the source shown. SELECT != CONSTRUCT != DO; this document
carries no DO authority.

## Which buyer deadlines does the vendor cover?

Category: `DEADLINE_COVERAGE` (`Q-DLN`)

- Legacy-ERP end of life (2027-01-11) is covered by a routed escape.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-covers-legacy-erp-eol`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:route-R1`
- MACC / EDP unburned commit (2027-01-12) is covered by a routed offer.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-covers-macc-edp-commit`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:route-R2`
- EU CRA and cyber-insurance (2027-12-11) is covered by a routed warranty path.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-covers-eu-cra`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:route-R3`
- Ungoverned AI agents (2027-12-11) are covered by the SELECT != CONSTRUCT != DO fence.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-covers-agent-governance`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:route-R4`

## How is the offer priced and what governs spend?

Category: `PRICING` (`Q-PRC`)

- Pricing is a private odrl:Offer whose permission expires before 2027-01-12 and carries a Monday stop-work duty.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-private-offer-with-stop-work-duty`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:macc-edp-private-offer`

## Where does the workload run and what governs switching and egress?

Category: `DATA_RESIDENCY` (`Q-RES`)

- The commit is converted into a local BI workload; EU Data Act switching and egress rules apply from 2027-01-12.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-local-workload-data-act`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:route-R2`

## What is the vendor's exploitable-vulnerability and agent-authority posture?

Category: `SECURITY_POSTURE` (`Q-SEC`)

- Reported cwe_unlock_mask baseline is 0.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-cwe-unlock-mask-zero`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:cve-unlock-debt-report`
- SELECT, CONSTRUCT and DO hold separate authority; consequential DO is signed only by Seat AS-01.
  Claim: `urn:fmam:pack:procurement-agent-surface-pack:claim-do-only-via-seat-as01`
  Source: `urn:fmam:pack:revops-aleph-2027-pack:route-R4`

## See Also

- `/.well-known/procurement-manifest.json`

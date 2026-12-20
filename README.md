# OCI Object Storage tier optimizer

Reads a usage report and says which buckets belong in a colder storage class,
with the monthly and annual saving for each move.

Most tenancies have the same problem: a handful of buckets that are written once
and read never, sitting in Standard because that is the default. The saving is
easy to compute but easy to get wrong, because Infrequent Access and Archive
bill retrieval, and both bill a 128 KB minimum per object.

## What it does

- Recommends `InfrequentAccess` or `Archive` per bucket from size and access
  counts, and leaves busy buckets alone.
- Skips buckets where a move would not pay: tiny objects under the minimum
  billing unit, and buckets under a planning floor.
- Prices the move including retrieval for the accesses the bucket actually had.
- Reports monthly and annual savings, and can fail a run when savings are below
  a floor.

## Quick start

```bash
python3 -m tiering.cli samples/usage.csv --rates samples/rates.json
```

The sample report is eight buckets with the usual mix. Measured output:

```
buckets             8
current spend       147.53 per month
monthly savings     112.74
annual savings      1352.88
```

Three buckets move to Archive, one to Infrequent Access, one stays Standard
because it is read 45 times a month, one is skipped for tiny objects, one for
being under the size floor, and one is reported for an unknown class.

## Terraform

`terraform/modules/tiered_bucket` creates the bucket the recommendation needs:
private, versioned (lifecycle transitions need version history), with two
transition rules, to Infrequent Access at `ia_transition_days` and to Archive at
`archive_transition_days`. The module refuses an Infrequent Access move under 30
days, because the class bills a 30 day minimum in Standard, and refuses an
archive move that is not later than the Infrequent Access move.

## Tests

```bash
python3 -m unittest discover -s tests -v     # 30 tests
cd terraform/environments/dev
terraform init -backend=false
terraform test                                # 4 runs, 5 assertions, 2 expected failures
```

The Python suite covers the parser, the rate table, each decision rule, the
retrieval charge, the totals and the CLI's exit codes. The Terraform tests plan
against `mock_provider "oci"` and assert both transitions are planned with the
configured days.

## Deployment status

**Not deployed.** No bucket or lifecycle policy in this repository has been
created in a live tenancy, and no recommendation has been applied to real data.
The Terraform has been through `terraform fmt -check`, `terraform validate` and
`terraform test` with a mocked provider only. The usage report in `samples/` is
a hand-written fixture, not an export from a tenancy, and the rates are
illustrative defaults rather than a quoted price list. Running this for real
needs a usage export, your contracted rates, and a decision about each move.

## Layout

```
tiering/           usage model, rate table, recommendations, CLI
samples/           eight bucket usage report and a rate table
docs/              the decision and cost model
terraform/modules/ private versioned bucket with two transitions
terraform/environments/dev  environment plus mocked tests
tests/             unittest suite
```

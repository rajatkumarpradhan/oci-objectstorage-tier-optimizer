# The tiering model

The optimiser answers one question per bucket: given how much is stored, how
often it is read, and what the classes cost, is this bucket in the right class?

## Inputs

A usage report CSV with one row per bucket:

| Column | Meaning |
| --- | --- |
| `bucket` | Bucket name. |
| `storage_class` | `Standard`, `InfrequentAccess` or `Archive`. |
| `size_gb` | Billable size in GB. |
| `objects` | Object count, used to compute the average object size. |
| `accesses_last_30d` | Read accesses in the last 30 days. |

A rate table JSON, optional:

```json
{
  "storage": { "Standard": 0.0255, "InfrequentAccess": 0.01, "Archive": 0.0026 },
  "retrieval": { "Standard": 0.0, "InfrequentAccess": 0.01, "Archive": 0.03 },
  "minimum_billable_object_kb": 128
}
```

The rates shipped in `samples/rates.json` are illustrative defaults for a
calculation you can read and change, not a quoted price list. Point `--rates` at
your own contracted rates before you use the numbers for a decision.

## Decision rules

1. An unknown class is reported as `UNKNOWN_STORAGE_CLASS` and left alone.
2. A bucket under the planning floor (1 GB by default) is skipped: the rounding
   in a usage report is larger than the saving.
3. A bucket whose average object is under the 128 KB minimum billing unit is
   reported as `TINY_OBJECTS_MINIMUM_BILLING`. Moving small objects to a colder
   class does not save, because the class bills at least 128 KB per object.
4. Zero or near-zero access moves to `Archive`; up to two accesses in 30 days
   moves to `InfrequentAccess`; anything busier stays `Standard`.
5. A bucket already in a class at least as cold as the recommendation is left
   alone (`ALREADY_OPTIMAL`).

## Cost model

Monthly cost is `size_gb * storage_rate`. A move also charges retrieval for the
accesses the bucket actually had: each access is treated as reading one average
object, so `retrieval_gb = (size_gb / objects) * accesses`. That is deliberately
conservative: it charges the whole object per access rather than the bytes read.

Savings are `current - target`, floored at zero for the totals, so a move that
would cost more never inflates the headline number.

## Exit codes

`0` normally, `1` when monthly savings are below `--min-savings`, `2` when the
usage report or rate table cannot be read. The `1` case is what makes this
usable in a review job: fail when a month of drift has left savings on the
table.

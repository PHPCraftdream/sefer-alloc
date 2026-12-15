#![allow(deprecated)]

use std::env;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

use sefer_alloc::ShardedRegion;
use serde_json::{json, Value};

const REGION_COUNTS: [usize; 3] = [8, 9, 16];
const PAIRS_PER_TRAVERSAL: usize = 288;
const TIMED_TRAVERSALS: usize = 8;
const PAIR_COUNT: usize = PAIRS_PER_TRAVERSAL * TIMED_TRAVERSALS;
const CYCLES: usize = 12;
const SHARDS: usize = 2;

fn check_pair(region: &ShardedRegion<u64>, value: u64) -> Result<u16, String> {
    let handle = region
        .insert(value)
        .map_err(|_| "insert returned the value".to_owned())?;
    let shard = handle.shard();
    if !region.remove(handle) {
        return Err("remove returned false".to_owned());
    }
    Ok(shard)
}

fn run_sample(regions_n: usize, cycle: usize, position: usize) -> Result<Value, String> {
    if !PAIRS_PER_TRAVERSAL.is_multiple_of(regions_n) {
        return Err("pair count must divide evenly among regions".to_owned());
    }
    let pairs_per_region = PAIRS_PER_TRAVERSAL / regions_n;
    let regions: Vec<_> = (0..regions_n)
        .map(|_| ShardedRegion::<u64>::with_shards(SHARDS, pairs_per_region + 1))
        .collect();
    let mut expected_shards = Vec::with_capacity(regions_n);
    for (region_index, region) in regions.iter().enumerate() {
        let value = u64::try_from(region_index).map_err(|e| e.to_string())?;
        expected_shards.push(check_pair(region, value)?);
    }
    for region in &regions {
        for value in 1..u64::try_from(pairs_per_region).map_err(|e| e.to_string())? {
            check_pair(region, value)?;
        }
    }
    let claims_before = ShardedRegion::<u64>::_tls_claim_count_for_tests();
    if claims_before != regions_n {
        return Err(format!(
            "priming claims {claims_before} != region count {regions_n}"
        ));
    }

    let start = Instant::now();
    for _ in 0..TIMED_TRAVERSALS {
        for region in &regions {
            for value in 0..u64::try_from(pairs_per_region).map_err(|e| e.to_string())? {
                let handle = region
                    .insert(value)
                    .map_err(|_| "timed insert returned the value".to_owned())?;
                if !region.remove(handle) {
                    return Err("timed remove returned false".to_owned());
                }
            }
        }
    }
    let elapsed_ns = u64::try_from(start.elapsed().as_nanos())
        .map_err(|e| format!("elapsed nanoseconds do not fit u64: {e}"))?;

    let expected_recoveries = if regions_n == 8 {
        0
    } else {
        regions_n * TIMED_TRAVERSALS
    };
    let mut identity_probes = 0usize;
    let mut identity_probe_matches = 0usize;
    for traversal in 0..TIMED_TRAVERSALS {
        for (region_index, region) in regions.iter().enumerate() {
            if regions_n > 8 {
                identity_probes += 1;
                let value = u64::try_from(
                    PAIR_COUNT + cycle * PAIR_COUNT + traversal * regions_n + region_index,
                )
                .map_err(|e| e.to_string())?;
                let shard = check_pair(region, value)?;
                if shard != expected_shards[region_index] {
                    return Err(format!("region {region_index} changed shard identity"));
                }
                identity_probe_matches += 1;
            }
        }
    }
    let claims_after = ShardedRegion::<u64>::_tls_claim_count_for_tests();
    if claims_after != regions_n || claims_after != claims_before {
        return Err(format!(
            "claims changed: before={claims_before}, after={claims_after}"
        ));
    }
    let expected_recovery_share =
        f64::from(u32::try_from(expected_recoveries).map_err(|e| e.to_string())?)
            / f64::from(u32::try_from(PAIR_COUNT).map_err(|e| e.to_string())?);
    Ok(json!({
        "schema": "p451.sample.v1",
        "cycle": cycle,
        "position": position,
        "regions": regions_n,
        "elapsed_ns": elapsed_ns,
        "pair_count": PAIR_COUNT,
        "expected_recovery_count": expected_recoveries,
        "expected_recovery_share": expected_recovery_share,
        "identity_probe_count": identity_probes,
        "identity_probe_matches": identity_probe_matches,
        "claims_before": claims_before,
        "claims_after": claims_after
    }))
}

fn output_dir() -> Result<PathBuf, String> {
    let mut args = env::args_os().skip(1);
    match (args.next(), args.next(), args.next()) {
        (Some(flag), Some(path), None) if flag == "--output-dir" => Ok(PathBuf::from(path)),
        _ => Err("usage: p451_sharded_region_recovery --output-dir <directory>".to_owned()),
    }
}

fn write_outputs(output: &Path, rows: &[Value]) -> io::Result<()> {
    fs::create_dir_all(output)?;
    for regions_n in REGION_COUNTS {
        let path = output.join(format!("regions-{regions_n}.jsonl"));
        let file = File::create(path)?;
        let mut writer = BufWriter::new(file);
        for row in rows.iter().filter(|row| row["regions"] == regions_n) {
            serde_json::to_writer(&mut writer, row)?;
            writer.write_all(b"\n")?;
        }
        writer.flush()?;
    }
    Ok(())
}

fn execute() -> Result<(), String> {
    let output = output_dir()?;
    let mut rows = Vec::with_capacity(CYCLES * REGION_COUNTS.len());
    for cycle in 0..CYCLES {
        let rotation = cycle % REGION_COUNTS.len();
        for offset in 0..REGION_COUNTS.len() {
            let regions_n = REGION_COUNTS[(rotation + offset) % REGION_COUNTS.len()];
            rows.push(run_sample(
                regions_n,
                cycle,
                cycle * REGION_COUNTS.len() + offset,
            )?);
        }
    }
    for row in &rows {
        serde_json::to_writer(io::stdout().lock(), row).map_err(|e| e.to_string())?;
        io::stdout()
            .lock()
            .write_all(b"\n")
            .map_err(|e| e.to_string())?;
    }
    write_outputs(&output, &rows).map_err(|e| e.to_string())?;
    Ok(())
}

fn main() {
    if let Err(error) = execute() {
        eprintln!("P451 measurement failed: {error}");
        std::process::exit(1);
    }
}

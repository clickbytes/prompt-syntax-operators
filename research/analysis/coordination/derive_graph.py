"""Derive the dependency order of a research plan from its input bindings."""
import argparse
import json
from graphlib import TopologicalSorter
from pathlib import Path


def names(values):
    return all(isinstance(v, str) and v.isidentifier() for v in values)


def fields(values):
    if not isinstance(values, list) or not names(values) or len(set(values)) != len(values):
        raise ValueError(f"Expected a list of distinct field names, got {values!r}")
    return set(values)


def referenced_tasks(bindings, catalog):
    if not isinstance(bindings, dict) or not names(bindings):
        raise ValueError("Expected a mapping from named input ports to result fields")
    producers = set()
    for port, ref in bindings.items():
        if not isinstance(ref, str) or ref.count(".") != 1:
            raise ValueError(f"Invalid reference for {port}: {ref!r}")
        producer, field = ref.split(".")
        if field not in catalog.get(producer, ()):
            raise ValueError(f"Unresolved reference for {port}: {ref}")
        if producer != "packet":
            producers.add(producer)
    return producers


def resolve_inputs(bindings, results):
    """Materialize declared input ports once the referenced producer results exist."""
    if not isinstance(results, dict) or any(not isinstance(output, dict) for output in results.values()):
        raise ValueError("Producer results must be objects with named fields")
    referenced_tasks(bindings, results)
    values = {}
    for port, ref in bindings.items():
        producer, field = ref.split(".")
        values[port] = results[producer][field]
    return values


def derive(plan):
    tasks = plan["tasks"]
    if not isinstance(tasks, dict) or not tasks or "packet" in tasks or not names(tasks):
        raise ValueError("Expected named tasks distinct from the initial packet")
    catalog = {name: fields(spec["outputs"]) for name, spec in tasks.items()}
    catalog["packet"] = fields(plan["packet_fields"])
    deps = {name: sorted(referenced_tasks(spec["inputs"], catalog)) for name, spec in tasks.items()}
    referenced_tasks(plan["returns"], catalog)
    sorter = TopologicalSorter(deps)
    sorter.prepare()
    waves = []
    while sorter.is_active():
        ready = sorted(sorter.get_ready())
        waves.append(ready)
        sorter.done(*ready)
    return {"predecessors": deps, "parallel_waves": waves}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(json.dumps(derive(json.loads(args.plan.read_bytes())), indent=2))

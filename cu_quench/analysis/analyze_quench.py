"""Analyze the Cu NPT example from Quloud job ZIPs or output directories. Requires NumPy and Matplotlib."""
import argparse
import csv
import re
from contextlib import ExitStack
from dataclasses import dataclass
from itertools import groupby, islice
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile, Path as ZipPath

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


@dataclass
class Job:
    name: str
    n: int
    seed: int
    cool: float
    wall_s: int          # LAMMPS Total wall time (whole seconds)
    thermo: np.ndarray  # time (ps), T (K), V/N, H/N
    times: np.ndarray
    origins: np.ndarray  # lower box bounds (Å)
    box: np.ndarray      # orthogonal box lengths (Å)
    xyz: np.ndarray      # scaled positions sorted by atom ID
    rdf: np.ndarray | None  # r (Å), g(r), time-averaged over the last 10 ps

    @property
    def final(self):
        t = self.thermo[:, 0]
        return self.thermo[t > t[-1] - 10].mean(axis=0)

    @property
    def label(self):
        return f"{self.cool:g} ps" if self.cool else "fcc, 300 K"


def parse_log(text):
    """Read settings echoed by LAMMPS and repeated thermo blocks by column name."""
    if "Total wall time:" not in text:
        raise ValueError("expected a completed Cu01 EAM run")
    dt = float(re.search(r"^timestep\s+(\S+)", text, re.M)[1])
    seed = int(re.search(r"^velocity all create\s+\S+\s+(\d+)", text, re.M)[1])
    ramps = [(float(a), float(b)) for a, b in re.findall(r"^fix \d+ all npt temp (\S+) (\S+) \S+ iso 0\.?0* 0\.?0* ", text, re.M)]
    steps = [int(s) for s in re.findall(r"^run (\d+)\s*$", text, re.M) if int(s)]
    duration = np.array(steps) * dt
    if ramps == [(300, 300)] and np.array_equal(duration, [20]):
        cool = 0.
    elif ramps == [(300, 2000), (2000, 2000), (2000, 300), (300, 300)] and len(steps) == 4 and np.allclose(duration[[0, 1, 3]], [20, 30, 20]):
        cool = duration[2]
    else:
        raise ValueError("unexpected NPT schedule")
    data = {}
    columns = None
    for line in text.splitlines():
        f = line.split()
        if f[:1] == ["Step"]:
            columns = [f.index(key) for key in ("Step", "Temp", "Volume", "Enthalpy")]
        elif columns is not None:
            if not f or not f[0].isdigit():
                columns = None
                continue
            step, temp, vol, h = [float(f[i]) for i in columns]
            data[step] = (step * dt, temp, vol, h)
    if not np.array_equal(sorted(data), np.arange(0, sum(steps) + 1, 100)):
        raise ValueError("incomplete thermo history")
    return dt, seed, cool, sum(steps), np.array([data[s] for s in sorted(data)])


def required_steps(n, seed, cool, dt, end):
    """Only the default 256-atom runs supply histories for the article's figures."""
    times = set()
    if n == 256 and seed == 345678 and cool:
        # Up to 51 samples from the 1 ps trajectory, including both cooling endpoints.
        times.update(50 + np.linspace(0, int(cool), min(51, int(cool) + 1), dtype=int))
        if cool == 10:
            times.update([0, *range(20, 51), *range(60, 81)])
    return {round(t / dt) for t in times} | {end}


def read_dump(lines, required, atom_count):
    steps, origins, boxes, positions = [], [], [], []
    for line in lines:
        if line.strip() != "ITEM: TIMESTEP":
            raise ValueError("expected dump timestep")
        step = int(next(lines))
        if next(lines).strip() != "ITEM: NUMBER OF ATOMS":
            raise ValueError("missing atom count")
        n = int(next(lines))
        if n != atom_count:
            raise ValueError("trajectory and thermo atom counts differ")
        if step not in required:
            # Skip the box, column header and n atoms without decoding their coordinates.
            for _ in islice(lines, n + 5):
                pass
            continue
        if next(lines).strip() != "ITEM: BOX BOUNDS pp pp pp":
            raise ValueError("expected a periodic orthogonal box")
        bounds = np.array([next(lines).split() for _ in range(3)], dtype=float)
        columns = next(lines).split()[2:]
        indices = [columns.index(key) for key in ("id", "type", "xs", "ys", "zs")]
        atoms = np.array([next(lines).split() for _ in range(n)], dtype=float)[:, indices]
        atoms = atoms[np.argsort(atoms[:, 0])]
        if not np.array_equal(atoms[:, 0], np.arange(1, n + 1)) or not np.all(atoms[:, 1] == 1):
            raise ValueError("expected consecutive IDs and one atom type")
        if steps and step == steps[-1]:
            continue
        steps.append(step)
        origins.append(bounds[:, 0])
        boxes.append(bounds[:, 1] - bounds[:, 0])
        positions.append(atoms[:, 2:])
    if steps != sorted(required):
        raise ValueError("trajectory is missing frames needed for this job")
    return np.array(steps), np.array(origins), np.array(boxes), np.array(positions)


def read_rdf(lines, end, dt):
    """Each LAMMPS block is an average over the preceding 100 MD steps."""
    blocks, steps = [], []
    for line in lines:
        if line.startswith("#") or not line.strip():
            continue
        step, n = map(int, line.split())
        rows = np.array([next(lines).split() for _ in range(n)], dtype=float)
        if end - 10 / dt < step <= end:
            if blocks and not np.array_equal(blocks[0][:, 0], rows[:, 1]):
                raise ValueError("RDF bin centers changed")
            blocks.append(rows[:, 1:3])
            steps.append(step)
    if not np.array_equal(steps, np.arange(end - round(10 / dt) + 100, end + 1, 100)):
        raise ValueError("incomplete RDF blocks")
    return np.mean(blocks, axis=0)


def read_job(path):
    with ExitStack() as files:
        root = path
        if path.is_file():
            z = files.enter_context(ZipFile(path))
            logs = [PurePosixPath(k) for k in z.namelist() if PurePosixPath(k).name == "log.lammps"]
            if not logs:
                return None
            if len(logs) != 1:
                raise ValueError("multiple logs in one job ZIP")
            root = ZipPath(z)
            if logs[0].parent.parts:
                root = root / str(logs[0].parent)
        log = (root / "log.lammps").read_text(encoding="utf-8")
        if not re.search(r"^pair_coeff \* \* Cu01\.eam\.alloy Cu\s*$", log, re.M) or "all npt temp" not in log:
            return None
        dt, seed, cool, end, thermo = parse_log(log)
        clock = re.search(r"^Total wall time: (\d+):(\d+):(\d+)\s*$", log, re.M)
        hours, minutes, seconds = map(int, clock.groups())
        wall_s = 3600 * hours + 60 * minutes + seconds
        sizes = set(re.findall(r"^Loop time .* with (\d+) atoms\s*$", log, re.M))
        if len(sizes) != 1:
            raise ValueError("expected the same atom count throughout the run")
        n = int(sizes.pop())
        needed = required_steps(n, seed, cool, dt, end)
        with (root / "QuloudJob.lammpstrj").open("r", encoding="utf-8") as f:
            steps, origins, box, xyz = read_dump(f, needed, n)
        rdf = None
        if n == 256 and seed == 345678:
            with (root / "QuloudJob.gr").open("r", encoding="utf-8") as f:
                rdf = read_rdf(f, end, dt)
    thermo[:, 2:] /= n
    name = path.stem if path.is_file() else path.name
    return Job(name, n, seed, cool, wall_s, thermo, steps * dt, origins, box, xyz, rdf)


def close_packing(xyz, box, cutoff=3.10):
    """Conventional fixed-cutoff CNA, classifying only fcc and hcp."""
    if min(box) <= 2 * cutoff:
        raise ValueError("box too small for the minimum-image neighbor list")
    neighbors = []
    for start in range(0, len(xyz), 64):
        delta = xyz[start:start + 64, None, :] - xyz[None, :, :]
        d = (delta - np.rint(delta)) * box
        bonded = np.sum(d * d, axis=2) < cutoff**2
        for j, row in enumerate(bonded):
            row[start + j] = False
            neighbors.append(set(np.flatnonzero(row)))
    labels = np.zeros(len(xyz), dtype=int)
    for i, shell in enumerate(neighbors):
        if len(shell) != 12:
            continue
        n421 = n422 = 0
        for j in shell:
            shared = shell & neighbors[j]
            if len(shared) != 4:
                break
            degrees = sorted(len(neighbors[k] & shared) for k in shared)
            if degrees == [1, 1, 1, 1]:    # two disjoint bonds (421)
                n421 += 1
            elif degrees == [0, 1, 1, 2]:  # a chain of two bonds (422)
                n422 += 1
            else:
                break
        if n421 == 12:
            labels[i] = 1
        elif n421 == n422 == 6:
            labels[i] = 2
    return labels, neighbors


def largest_ordered_cluster(xyz, labels, neighbors):
    """Connect close-packed atoms. A cycle with net image shift winds around the box."""
    remaining = set(np.flatnonzero(labels))
    largest = 0
    largest_wrap = set()
    while remaining:
        root = remaining.pop()
        images = {root: np.zeros(3, dtype=int)}
        stack = [root]
        wraps = set()
        while stack:
            i = stack.pop()
            for j in neighbors[i]:
                if labels[j] == 0:
                    continue
                image = images[i] - np.rint(xyz[j] - xyz[i]).astype(int)
                if j in images:
                    wraps.update(np.flatnonzero(image != images[j]))
                else:
                    images[j] = image
                    remaining.remove(j)
                    stack.append(j)
        if len(images) > largest:
            largest, largest_wrap = len(images), wraps
    return largest, "".join("xyz"[axis] for axis in sorted(largest_wrap)) or "-"


def msd(job, start, stop):
    use = (job.times >= start) & (job.times <= stop)
    xyz, box = job.xyz[use], job.box[use]
    delta = np.diff(xyz, axis=0)
    # Follow the nearest periodic image between frames in scaled coordinates,
    # then use the instantaneous NPT box to convert to Cartesian coordinates.
    travel = np.cumsum(delta - np.rint(delta), axis=0)
    unfolded = (xyz[0] + travel) * box[1:, None, :]
    origin = job.origins[use]
    disp = unfolded - xyz[0] * box[0] + (origin[1:] - origin[0])[:, None, :]
    return job.times[use] - start, np.r_[0., np.mean(np.sum(disp**2, axis=2), axis=1)]


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows(rows)


def save_plot(fig, path):
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def legend(ax, ncol=3):
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=ncol, frameon=False)


def analyze(jobs, out):
    refs = [j for j in jobs if not j.cool]
    ref = min(refs, key=lambda j: (j.seed != 345678, j.seed), default=None)
    summary, counts = summarize(jobs, ref, out)
    reps = {j.cool: j for j in jobs if j.rdf is not None}
    if reps:
        colors = {0: "#424b54", 10: "#bb541d", 50: "#268273", 200: "#235c90", 1000: "#884b86"}
        for duration in reps:
            colors.setdefault(duration, plt.cm.tab10(len(colors) % 10))
        plot_rdf(reps, colors, out)
        sections = [j for t, j in reps.items() if t in (0, 10, 200)]
        if sections:
            plot_sections(sections, counts, out)
        quenches = [j for j in reps.values() if j.cool]
        if quenches:
            plot_cooling(quenches, colors, out)
        if 10 in reps:
            plot_protocol(reps[10], quenches, colors, out)
            plot_melting(reps[10], out)
        if ref:
            plot_seeds(summary, colors, out)
    return summary


def summarize(jobs, ref, out):
    summary, counts = [], {}
    for j in jobs:
        labels, neighbors = close_packing(j.xyz[-1], j.box[-1])
        largest, wraps = largest_ordered_cluster(j.xyz[-1], labels, neighbors)
        counts[j.name] = labels
        _, temp, vol, h = j.final
        fcc, hcp = (np.count_nonzero(labels == k) for k in (1, 2))
        sensitivity = [np.count_nonzero(close_packing(j.xyz[-1], j.box[-1], rc)[0]) for rc in (3.0, 3.2)]
        dh = (h - ref.final[3]) * 1000 if ref else ""
        dv = (vol / ref.final[2] - 1) * 100 if ref else ""
        summary.append({"job": j.name, "N": j.n, "seed": j.seed, "cool_ps": j.cool,
                        "rate_K_s": 1.7e15 / j.cool if j.cool else "", "T_K": temp,
                        "V_A3_atom": vol, "H_eV_atom": h, "dV_pct": dv, "dH_meV_atom": dh,
                        "fcc": fcc, "hcp": hcp, "close_packed_pct": (fcc + hcp) / j.n * 100,
                        "count_rc3.00": sensitivity[0], "count_rc3.20": sensitivity[1],
                        "largest_cluster": largest, "winding_axes": wraps, "wall_s": j.wall_s})
    write_csv(out / "summary.csv", summary[0].keys(), (row.values() for row in summary))
    return summary, counts


def plot_rdf(representatives, colors, out):
    fig, ax = plt.subplots(figsize=(5.4, 3.1), layout="constrained")
    rows = []
    for duration, j in representatives.items():
        ax.plot(*j.rdf.T, color=colors[duration], label=j.label)
        rows.extend((duration, r, g) for r, g in j.rdf)
    write_csv(out / "rdf.csv", ["cool_ps", "r_A", "g_r"], rows)
    ax.set(xlabel="Cu–Cu distance (Å)", ylabel="g(r)", xlim=(2, 5.5), ylim=(0, None))
    legend(ax)
    save_plot(fig, out / "rdf.png")


def plot_sections(reps, counts, out):
    fig, axes = plt.subplots(1, len(reps), figsize=(2.1 * len(reps), 2.65), squeeze=False, layout="constrained")
    for ax, j in zip(axes[0], reps):
        # Same physical slab thickness in each periodic cube. Coordinates in Å.
        xyz = (j.xyz[-1] % 1) * j.box[-1]
        take = abs(xyz[:, 2] - j.box[-1, 2] / 2) <= 2
        for k, color in enumerate(("#a9b5bc", "#2471a3", "#e59237")):
            pts = xyz[take & (counts[j.name] == k)]
            ax.scatter(pts[:, 0], pts[:, 1], s=21, color=color, edgecolors="white", linewidth=.3)
        ax.set(title=j.label, xlabel="x (Å)", aspect="equal", xlim=(0, max(r.box[-1, 0] for r in reps)),
               ylim=(0, max(r.box[-1, 1] for r in reps)))
    axes[0, 0].set_ylabel("y (Å)")
    save_plot(fig, out / "sections.png")


def plot_protocol(j, quenches, colors, out):
    fig = plt.figure(figsize=(5.4, 4.5), layout="constrained")
    grid = fig.add_gridspec(2, 2)
    cell = fig.add_subplot(grid[0, 0], projection="3d")
    initial = (j.xyz[0] % 1) * j.box[0]
    cell.scatter(*initial.T, s=10, color="#a95f39")
    for a in (0, 1):
        for b in (0, 1):
            for axis in range(3):
                endpoints = np.roll([[0, a, b], [1, a, b]], axis, axis=1) * j.box[0]
                cell.plot(*endpoints.T, color="#666666", lw=0.65)
    cell.set_box_aspect(j.box[0])
    cell.set_axis_off()
    cell.set_title(f"fcc Cu · {j.n} atoms")
    detail = fig.add_subplot(grid[0, 1])
    schedule = fig.add_subplot(grid[1, :])
    end = 70 + max(run.cool for run in quenches)
    for ax, stop in ((detail, min(120, end)), (schedule, end)):
        ax.plot([0, 20, 50], [300, 2000, 2000], color=".25")
        for run in quenches:
            ax.plot([50, 50 + run.cool, 70 + run.cool], [2000, 300, 300],
                    label=run.label, color=colors[run.cool])
        ax.set(xlim=(0, stop), yticks=[300, 1000, 2000],
               xlabel="Time from start (ps)", ylabel="Target (K)")
    detail.set_title(f"First {min(120, end):g} ps")
    schedule.legend(loc="upper right", ncol=2, frameon=False)
    save_plot(fig, out / "protocol.png")


def plot_melting(j, out):
    t = j.thermo[:, 0]
    fig, (volume, motion) = plt.subplots(1, 2, figsize=(7.1, 3.0), layout="constrained")
    vrows = []
    for stop in range(1, 51):
        temp, vol = j.thermo[(t > stop - 1) & (t <= stop), 1:3].mean(axis=0)
        vrows.append((stop, temp, vol))
    ends, _, vols = np.array(vrows).T
    volume.plot(ends, vols, color="#405d72")
    volume.axvline(20, color=".55", linestyle=":")
    volume.set(xlabel="Time from start (ps)", ylabel="Volume (Å³/atom)")
    mrows = []
    for start, stop, label, color in [(20, 50, "2000 K", "#bb541d"), (j.times[-1] - 20, j.times[-1], "300 K after quench", "#235c90")]:
        lag, values = msd(j, start, stop)
        motion.plot(lag, values, color=color, label=label)
        mrows.extend(zip([label] * len(lag), lag, values))
    motion.set(xlabel="Time in hold (ps)", ylabel="MSD (Å²)", ylim=(0, None))
    legend(motion, 1)
    write_csv(out / "heating.csv", ["end_ps", "T_K", "V_A3_atom"], vrows)
    write_csv(out / "motion.csv", ["hold", "lag_ps", "MSD_A2"], mrows)
    save_plot(fig, out / "melting.png")


def plot_cooling(quenches, colors, out):
    fig, (enthalpy, fraction) = plt.subplots(2, 1, figsize=(5.4, 4.7), layout="constrained", sharex=True)
    curve_rows, cna_rows = [], []
    for j in quenches:
        t = j.thermo[:, 0]
        # 20 common intervals in target temperature, averaging all thermo samples in each.
        edges = np.linspace(50, 50 + j.cool, 21)
        curve = []
        for left, right in zip(edges, edges[1:]):
            temp, vol, h = j.thermo[(t > left) & (t <= right), 1:].mean(axis=0)
            target = 2000 - 1700 * ((left + right) / 2 - 50) / j.cool
            curve.append([target, h])
            curve_rows.append((j.cool, j.seed, target, temp, h, vol))
        enthalpy.plot(*np.array(curve).T, label=j.label, color=colors[j.cool])
        curve = []
        # Sample at most 51 trajectory frames during cooling, including endpoints.
        ix = np.flatnonzero((j.times >= 50) & (j.times <= 50 + j.cool))
        for k in ix:
            labels, _ = close_packing(j.xyz[k], j.box[k])
            fcc, hcp = (np.count_nonzero(labels == m) for m in (1, 2))
            target = 2000 - 1700 * (j.times[k] - 50) / j.cool
            curve.append([target, (fcc + hcp) / j.n * 100])
            cna_rows.append((j.cool, j.seed, j.times[k], target, fcc, hcp))
        fraction.plot(*np.array(curve).T, marker=".", markersize=3, color=colors[j.cool])
    for ax in (enthalpy, fraction):
        ax.set(xlim=(2000, 300))
    fraction.set_xlabel("Cooling target (K)")
    enthalpy.set_ylabel("Enthalpy (eV/atom)")
    fraction.set_ylabel("fcc + hcp (%)")
    fraction.set_ylim(-2, 102)
    legend(enthalpy, 4)
    write_csv(out / "cooling.csv", ["cool_ps", "seed", "target_K", "T_K", "H_eV_atom", "V_A3_atom"], curve_rows)
    write_csv(out / "cooling_cna.csv", ["cool_ps", "seed", "time_ps", "target_K", "fcc", "hcp"], cna_rows)
    save_plot(fig, out / "cooling.png")


def plot_seeds(summary, colors, out):
    fig, ax = plt.subplots(figsize=(5.1, 3.4), layout="constrained")
    for cool, group in groupby(summary, key=lambda r: r["cool_ps"]):
        rows = list(group)
        ax.scatter([r["close_packed_pct"] for r in rows], [r["dH_meV_atom"] for r in rows],
                   color=colors.get(cool, ".5"), marker="o" if cool else "s",
                   label=f"{cool:g} ps" if cool else "fcc, 300 K", s=39)
    ax.set(xlabel="fcc + hcp (%)", ylabel="ΔH (meV/atom)")
    legend(ax)
    save_plot(fig, out / "seeds.png")


def cooling_time_comparison(rows, out):
    rows = [r for r in rows if r["cool_ps"]]
    if not rows:
        return
    metrics = ["close_packed_pct", "dH_meV_atom", "dV_pct"]
    ranges = []
    for (n, cool), group in groupby(rows, key=lambda r: (r["N"], r["cool_ps"])):
        samples = list(group)
        bounds = []
        for metric in metrics:
            values = [r[metric] for r in samples if r[metric] != ""]
            bounds.extend([min(values), max(values)] if values else ["", ""])
        ranges.append([n, cool, len(samples), *bounds])
    fields = [metric + suffix for metric in metrics for suffix in ("_min", "_max")]
    write_csv(out / "ranges.csv", ["N", "cool_ps", "runs", *fields], ranges)

    fig, axes = plt.subplots(3, 1, figsize=(5.4, 6.0), sharex=True, layout="constrained")
    series = sorted({(r["N"], r["seed"]) for r in rows}, key=lambda k: (k[0], k[1] != 345678, k[1]))
    offsets = np.arange(len(series)) - (len(series) - 1) / 2
    grays = [".15", ".40", ".58", ".30"]
    markers = ["o", "s", "^", "v"]
    for i, (n, seed) in enumerate(series):
        samples = [r for r in rows if (r["N"], r["seed"]) == (n, seed)]
        for ax, metric in zip(axes, metrics):
            points = [r for r in samples if r[metric] != ""]
            x = np.array([r["cool_ps"] for r in points]) * 10**(0.034 * offsets[i])
            ax.scatter(x, [r[metric] for r in points], label=f"{n} / {seed}",
                       marker="D" if n == 2048 else markers[i % len(markers)],
                       facecolors="white" if n == 2048 else grays[i % len(grays)],
                       edgecolors=".15", linewidths=1, s=38)
    ticks = sorted({r["cool_ps"] for r in rows})
    axes[-1].set_xscale("log")
    axes[-1].set_xticks(ticks, [f"{tick:g}" for tick in ticks])
    axes[-1].minorticks_off()
    axes[-1].set_xlabel("Cooling time (ps)")
    for ax, label in zip(axes, ["fcc + hcp (%)", "ΔH (meV/atom)", "ΔV (%)"]):
        ax.set_ylabel(label)
        ax.grid(axis="x", color=".88", linewidth=.7)
        ax.set_axisbelow(True)
    axes[0].legend(title="Atoms / seed", loc="lower center", bbox_to_anchor=(.5, 1.01),
                   ncol=3, fontsize=10, frameon=False, columnspacing=1)
    save_plot(fig, out / "cooling_time.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="directory containing job ZIPs or job directories")
    parser.add_argument("--out", default=Path("cu_quench_results"), type=Path)
    args = parser.parse_args()
    jobs, seen = [], set()
    paths = list(args.folder.glob("*.zip"))
    paths.extend(log.parent for log in args.folder.glob("*/log.lammps"))
    if (args.folder / "log.lammps").is_file():
        paths = [args.folder]
    for path in sorted(paths):
        try:
            job = read_job(path)
        except (OSError, BadZipFile, KeyError, ValueError, StopIteration, AttributeError, IndexError) as e:
            parser.exit(1, f"{path.name}: unsuitable or incomplete Cu output ({e})\n")
        if job is None:
            continue
        key = (job.n, job.cool, job.seed)
        if key in seen:
            parser.exit(1, f"{path.name}: repeated atom count, cooling time and seed {key}\n")
        jobs.append(job)
        seen.add(key)
    if not jobs:
        parser.exit(1, "No Cu jobs found. Extract the sample bundle to obtain the individual job ZIPs.\n")
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    rows = []
    for n in sorted({j.n for j in jobs}):
        dest = args.out / f"N{n}"
        dest.mkdir(parents=True, exist_ok=True)
        group = sorted((j for j in jobs if j.n == n), key=lambda j: (j.cool, j.seed))
        rows.extend(analyze(group, dest))
        print(dest / "summary.csv")
    cooling_time_comparison(rows, args.out)
    if any(j.cool for j in jobs):
        print(args.out / "ranges.csv")

if __name__ == "__main__":
    main()

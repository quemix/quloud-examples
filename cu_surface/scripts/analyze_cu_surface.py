"""Compare Cu surface energies and Wulff shapes from Quloud output ZIPs."""
import argparse
import csv
import json
import struct
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np


CONVERSION = 16.02176634  # eV/Å² to J/m²
RY_EV = 13.605693122994
BOHR_A = 0.529177210903
# Colors distinguish facet families throughout the three figures.
COLORS = {"111": "#237a75", "100": "#cb7540", "110": "#7863a7"}


# A method keeps its marker and ink; polygon fills always encode face families.
METHOD_STYLE = {
    "EAM": ("#424b54", "o"),
    "QE": ("#235c90", "D"),
    "CHGNet": ("#932d38", "^"),
    "SevenNet": ("#33652c", "s"),
    "UMA": ("#875d15", "P"),
}


@dataclass
class Box:
    cell: np.ndarray
    xyz: np.ndarray


def read_box(body):
    """LAMMPS atomic-style restricted triclinic data (not trajectory bounds)."""
    lengths = []
    for axis in "xyz":
        low, high = re.search(rf"^\s*(\S+)\s+(\S+)\s+{axis}lo {axis}hi", body, re.M).groups()
        lengths.append(float(high) - float(low))
    tilt = re.search(r"^\s*(\S+)\s+(\S+)\s+(\S+)\s+xy xz yz", body, re.M)
    cell = np.diag(lengths)
    if tilt:
        cell[1, 0], cell[2, 0], cell[2, 1] = map(float, tilt.groups())
    atom_block = re.search(r"^Atoms[^\n]*\n\s*\n(.+?)(?:\n\s*\n|\Z)", body, re.M | re.S)
    xyz = np.array([[float(x) for x in line.split()[2:5]]
                    for line in atom_block[1].strip().splitlines()])
    if len(xyz) != int(re.search(r"^\s*(\d+)\s+atoms\s*$", body, re.M)[1]):
        raise ValueError("Incomplete atomic coordinates")
    return Box(cell, xyz)


@dataclass
class Job:
    method: str
    box: Box                      # Initial structure
    energy: float                 # Final cell energy in eV
    bulk_a: float | None = None   # Conventional lattice constant of a relaxed bulk
    start: float | None = None
    mesh: str = ""
    stop: str = ""
    settings: tuple = ()          # Input lines that specify the calculation


def lammps_job(read):
    log = read("log.lammps").decode()
    if not re.search(r"^minimize\s", log, re.M):
        return None
    if re.search(r"^pair_coeff\s+\*\s+\*\s+(?:\S*/)?Cu01\.eam\.alloy\s+Cu\s*$", log, re.M):
        method = "EAM"
    elif "pair_style chgnet /opt/chgnet/chgnet.pt" in log and "pair_coeff 1 1 29" in log:
        method = "CHGNet"
    else:
        return None
    initial, final = [read_box(read(n).decode()) for n in ("QuloudJob.lmp", "QuloudJob.out.lmp")]
    if len(initial.xyz) != len(final.xyz):
        raise ValueError("Use an unreplicated cell for the surface-energy series")
    stop = re.search(r"Stopping criterion = (.*)", log)
    if not stop or "Total wall time:" not in log:
        raise ValueError("Incomplete LAMMPS minimization")
    if stop[1] != "force tolerance" and not (method == "CHGNet" and stop[1] == "linesearch alpha is zero"):
        raise ValueError(f"{method}: {stop[1]}")
    energies = re.search(r"Energy initial, next-to-last, final =\s*\n\s*(\S+)\s+\S+\s+(\S+)", log)
    a = None
    if " all box/relax " in log:
        a = final.cell[0, 0]
        if len(final.xyz) != 4 or not np.allclose(final.cell, np.eye(3)*a, atol=1e-5):
            raise ValueError("Expected the cubic four-atom bulk")
    settings = tuple(re.findall(r"^(?:boundary|replicate|pair_style|pair_coeff|fix|minimize) .*$", log, re.M))
    return Job(method, initial, float(energies[2]), a, float(energies[1]), stop=stop[1], settings=settings)


def qe_job(read):
    inp = read("QuloudJob.scf.in").decode()
    if "Cu.pbe-dn-kjpaw_psl.1.0.0.UPF" not in inp:
        return None
    text = read("QuloudJob.scf.out").decode()
    if (json.loads(read("QuloudJob.exit_status.json"))["code"] != "QE_SUCCESS"
            or "JOB DONE" not in text or "bfgs converged" not in text):
        raise ValueError("Incomplete QE relaxation")
    # Match collect_qe.py: the printed crystal axes set A; the last ! line
    # includes the new-basis SCF after vc-relax.
    alat = float(re.search(r"lattice parameter \(alat\)\s*=\s*([\d.]+)", text)[1])
    axes = re.findall(r"^\s*a\([123]\) = \( *([^()]+?) *\)", text, re.M)[:3]
    cell = np.array([list(map(float, v.split())) for v in axes]) * alat * BOHR_A
    positions = re.search(r"ATOMIC_POSITIONS\s*[{(]crystal[})]\s*\n((?:Cu\s+[^\n]+\n)+)", inp)
    frac = np.array([list(map(float, line.split()[1:4])) for line in positions[1].splitlines()])
    box = Box(cell, frac @ cell)
    if len(frac) != int(re.search(r"number of atoms/cell\s*=\s*(\d+)", text)[1]):
        raise ValueError("Inconsistent QE atom count")
    energies = re.findall(r"^!\s+total energy\s*=\s*([-\d.]+) Ry", text, re.M)
    mesh = re.search(r"K_POINTS\s+automatic\s*\n(\d+)\s+(\d+)\s+(\d+)\s+0\s+0\s+0", inp)
    a = None
    if "vc-relax" in inp:
        p = re.search(r"CELL_PARAMETERS \(alat=\s*([\d.]+)\)\s*([-\d.]+)",
                      text.split("Begin final coordinates")[-1])
        if len(frac) != 1:
            raise ValueError("Expected a one-atom fcc primitive bulk")
        a = 2 * abs(float(p[2])) * float(p[1]) * BOHR_A
    settings = tuple(line.strip() for line in inp.splitlines()
                     if "=" in line and line.strip().split()[0] not in ("A", "B", "C", "nat"))
    return Job("QE", box, float(energies[-1]) * RY_EV, a, mesh="x".join(mesh.groups()),
               stop="bfgs converged", settings=(*settings, "Cu.pbe-dn-kjpaw_psl.1.0.0.UPF",
                                                 "k = " + " ".join(mesh.groups()) + " 0 0 0"))


def trajectory_frames(data):
    """Read first/last frames of ASE-Trajectory v1 in the published ULM v3 layout."""
    if data[:24] != b"- of UlmASE-Trajectory  ":
        raise ValueError("Expected an ASE ULM trajectory")
    version, count, index = struct.unpack_from("<3q", data, 24)
    if version != 3 or count < 1 or not 0 <= index <= len(data) - 8*count:
        raise ValueError("Invalid or unsupported ULM index")

    def frame(i):
        offset, = struct.unpack_from("<q", data, index + 8*i)
        if not 0 <= offset <= len(data)-8:
            raise ValueError("Invalid ULM frame offset")
        size, = struct.unpack_from("<q", data, offset)
        if not 0 < size <= len(data)-offset-8:
            raise ValueError("Invalid ULM frame size")
        return json.loads(data[offset+8:offset+8+size])

    first, last = frame(0), frame(count-1)
    if first.get("version") != 1:
        raise ValueError("Unsupported ASE trajectory version")

    def array(record, entry):
        shape, dtype, offset = entry["ndarray"]
        if len(shape) != 2 or shape[1] != 3 or shape[0] < 1 or dtype not in ("float32", "float64"):
            raise ValueError("Expected a floating-point array of atomic vectors")
        order = "<" if record.get("_little_endian", True) else ">"
        return np.frombuffer(data, dtype=np.dtype(dtype).newbyteorder(order),
                             count=shape[0]*3, offset=offset).reshape(shape)

    box = Box(np.array(first["cell"]), array(first, first["positions."]))
    calc = last["calculator."]
    forces = array(last, calc["forces."])
    if forces.shape != box.xyz.shape:
        raise ValueError("Inconsistent ASE atom count")
    return box, np.array(last["cell"]), calc["energy"], np.linalg.norm(forces, axis=1).max()


def ase_job(read):
    inp = json.loads(read("ase.in"))
    method = {("7net", "7net-mf-ompa"): "SevenNet", ("fairchem", "uma-s-1p1"): "UMA"}.get(
        (inp.get("provider"), inp.get("model_name")))
    if not method or inp.get("mode") != "opt":
        return None
    if json.loads(read("QuloudJob.exit_status.json"))["code"] != "ASEMD_SUCCESS":
        raise ValueError("Incomplete ASE optimization")
    box, cell, energy, fmax = trajectory_frames(read("QuloudJob.traj"))
    if fmax >= inp["opt"]["fmax"]:
        raise ValueError("ASE force tolerance not reached")
    a = np.linalg.norm(cell[0]) if inp["opt"]["latopt"] else None
    return Job(method, box, energy, a, stop="force tolerance", settings=(json.dumps(inp, sort_keys=True),))


def jobs(folder):
    """Dispatch per output directory, independent of the enclosing folder and ZIP names."""
    readers = {"log.lammps": lammps_job, "QuloudJob.scf.in": qe_job, "ase.in": ase_job}
    for path in sorted(folder.rglob("*.zip")):
        with ZipFile(path) as z:
            for entry in z.namelist():
                marker = PurePosixPath(entry)
                if marker.name in readers:
                    try:
                        job = readers[marker.name](lambda name: z.read(str(marker.parent / name)))
                    except (ValueError, KeyError, AttributeError, IndexError, TypeError, struct.error) as err:
                        raise ValueError(f"{path}/{entry}: {err}") from err
                    if job:
                        yield job
    for name, reader in readers.items():
        for marker in sorted(folder.rglob(name)):
            job = reader(lambda n: (marker.parent / n).read_bytes())
            if job:
                yield job


def slab_geometry(box):
    """Identify the article's unreduced cuts of the four-atom fcc conventional cell."""
    u, v, w = box.cell
    b_over_a = np.linalg.norm(v) / np.linalg.norm(u)
    cos_angle = np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))
    for hkl, ratio, cosine, scale, planes in [
        ("111", 1, 0.5, np.sqrt(2), 1),
        ("100", 1, 0, 1, 2),
        ("110", np.sqrt(2), 0, 1, 2),
    ]:
        if np.allclose([b_over_a, cos_angle], [ratio, cosine], atol=1e-4):
            break
    else:
        raise ValueError("Use the conventional fcc cell and the article's unreduced slab settings.")
    a = np.linalg.norm(u) / scale
    d_hkl = a / np.sqrt(sum(int(i)**2 for i in hkl))
    z = np.sort(box.xyz[:, 2])
    layers = 1 + np.count_nonzero(np.diff(z) > 0.05)
    size = layers / planes
    vac_size = w[2] / d_hkl - size
    if not np.allclose([size, vac_size], np.rint([size, vac_size]), atol=1e-4) or len(z) != 4 * round(size):
        raise ValueError(f"Inconsistent fcc ({hkl}) slab or vacuum setting")
    return hkl, a, layers, round(size), round(vac_size), np.linalg.norm(np.cross(u, v)), w[2] - np.ptp(z)


def surface_map(selected, out):
    """Tile the initial top layer in the ab plane and crop equal real-space windows."""
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.8), layout="constrained")
    for ax, hkl in zip(axes, COLORS):
        box = selected[hkl][1]
        u, v = box.cell[:2, :2]
        top = box.xyz[np.abs(box.xyz[:, 2] - box.xyz[:, 2].max()) < 0.05, :2]
        frac = (top - top[0]) @ np.linalg.inv(box.cell[:2, :2])
        sites = ((frac % 1) + np.array(list(product(range(-6, 7), repeat=2)))[:, None, :]) @ [u, v]
        xy = sites.reshape(-1, 2)
        ax.scatter(*xy.T, s=85, c=COLORS[hkl], linewidths=0)
        ax.set(xlim=(-4.5, 4.5), ylim=(-4.5, 4.5), aspect="equal", xticks=[], yticks=[], title=f"({hkl})")
        ax.set_xlabel(f"{len(top) / selected[hkl][0]['area_A2']:.3f} atoms/Å²")
    fig.savefig(out / "surface_layers.png", dpi=190, bbox_inches="tight")
    plt.close(fig)


def convergence(rows, out):
    fig, ax = plt.subplots(figsize=(4.8, 3.7))
    lattice_handles = []
    for bulk_match, marker, line, label in [(True, "o", "-", "Equilibrium lattice"),
                                            (False, "s", ":", "mp-30 lattice")]:
        style = dict(marker=marker, linestyle=line, lw=1.5, ms=4.5,
                     markerfacecolor="auto" if bulk_match else "white")
        lattice_handles.append(Line2D([], [], color="0.3", label=label, **style))
        for hkl, color in COLORS.items():
            points = sorted((r["layers"], r["gamma_J_m2"]) for r in rows
                            if r["hkl"] == hkl and r["at_bulk_a"] == bulk_match and r["vacuum_size"] == 4)
            if points:
                x, y = zip(*points)
                ax.plot(x, y, color=color, **style)
    fig.legend(handles=lattice_handles, loc="upper center", ncol=2, frameon=False)
    face_handles = [Patch(color=c, label=f"({h})") for h, c in COLORS.items()]
    ax.legend(handles=face_handles, loc="lower center", bbox_to_anchor=(0.5, 1),
              ncol=3, frameon=False)
    ax.set(xlabel="Number of atomic layers", ylabel="EAM surface energy (J/m²)")
    ax.grid(axis="y", alpha=.22)
    fig.tight_layout(rect=(0, 0, 1, .93), pad=.45)
    fig.savefig(out / "convergence.png", dpi=190, bbox_inches="tight")
    plt.close(fig)


def wulff(gamma, method, out):
    """Intersect the 26 half spaces, then order each face's vertices about its center."""
    planes = [n for n in product((-1, 0, 1), repeat=3) if any(n)]
    family = ["1" * sum(map(abs, n)) + "0" * (3 - sum(map(abs, n))) for n in planes]
    normals = np.array(planes) / np.linalg.norm(planes, axis=1)[:, None]
    distances = np.array([gamma[h] for h in family])
    vertices = []
    for triple in combinations(range(len(planes)), 3):
        m = normals[list(triple)]
        if abs(np.linalg.det(m)) < 1e-10:
            continue
        point = np.linalg.solve(m, distances[list(triple)])
        if np.all(normals @ point <= distances + 1e-9):
            vertices.append(point)
    vertices = np.unique(np.round(vertices, 10), axis=0)
    areas = dict.fromkeys(COLORS, 0.)
    polygons = []
    for h, normal, d in zip(family, normals, distances):
        face = vertices[np.abs(vertices @ normal - d) < 1e-8]
        if len(face) < 3:
            continue
        centered = face - face.mean(axis=0)
        e1 = centered[0] / np.linalg.norm(centered[0])
        angle = np.arctan2(centered @ np.cross(normal, e1), centered @ e1)
        poly = face[np.argsort(angle)]
        area = np.cross(poly, np.roll(poly, -1, axis=0)).sum(axis=0) @ normal / 2
        areas[h] += abs(area)
        polygons.append((h, d, poly, abs(area)))
    if method in ("QE", "EAM"):
        # Each face bounds a pyramid of volume area * distance / 3.
        scale = (sum(d * area / 3 for _, d, _, area in polygons)) ** (1 / 3)
        fig = plt.figure(figsize=(3.4, 3.25))
        ax = fig.add_axes([0, .10, 1, .86], projection="3d", proj_type="ortho")
        for h, _, poly, _ in polygons:
            ax.add_collection3d(Poly3DCollection([poly / scale], facecolor=COLORS[h],
                                                 edgecolor="white", linewidth=.8))
        limit = .63  # Both unit-volume shapes use identical axes.
        ax.set(xlim=(-limit, limit), ylim=(-limit, limit), zlim=(-limit, limit), box_aspect=(1, 1, 1))
        ax.view_init(elev=20, azim=28)
        ax.set_axis_off()
        color, marker = METHOD_STYLE[method]
        fig.legend(handles=[Line2D([], [], ls="", color=color, marker=marker, label=method)],
                   loc="upper center", frameon=False, handlelength=.8)
        fig.legend(handles=[Patch(color=c, label=f"{{{h}}}\n{areas[h]/sum(areas.values()):.1%}")
                            for h, c in COLORS.items()], loc="lower center", ncol=3, frameon=False,
                   handlelength=1, columnspacing=.8)
        filename = "wulff.png" if method == "EAM" else "wulff_qe.png"
        fig.savefig(out / filename, dpi=190)
        plt.close(fig)
    total = sum(areas.values())
    return {h: 100 * a / total for h, a in areas.items()}


def shape_summary(gamma, method, out):
    g111, g100, g110 = (gamma[h] for h in COLORS)
    threshold = min(np.sqrt(2) * g100, np.sqrt(1.5) * g111)
    areas = wulff(gamma, method, out)
    return dict(method=method, **{f"gamma_{h}": gamma[h] for h in COLORS},
                ratio_100_111=g100/g111, ratio_110_111=g110/g111,
                threshold=threshold, margin=threshold-g110,
                **{f"area_pct_{h}": areas[h] for h in COLORS})


def plot_margins(summaries, out):
    fig, ax = plt.subplots(figsize=(5.2, 2.8), layout="constrained")
    for y, r in enumerate(summaries):
        color, marker = METHOD_STYLE[r["method"]]
        ax.plot([0, r["margin"]], [y, y], color=color, lw=1.5)
        ax.plot(r["margin"], y, marker=marker, color=color, ms=8)
    ax.axvline(0, color=".4", lw=1)
    ax.set(yticks=range(len(summaries)), yticklabels=[r["method"] for r in summaries],
           xlabel="Threshold − γ₁₁₀ (J/m²)")
    ax.invert_yaxis()
    ax.margins(x=.12, y=.12)
    fig.savefig(out / "wulff_margin.png", dpi=190)
    plt.close(fig)


def slab_row(job, eb, a0):
    box = job.box
    n = len(box.xyz)
    if job.method == "EAM":
        hkl, a, layers, size, vacuum, area, gap = slab_geometry(box)
    else:
        u, v, w = box.cell
        ratio = np.linalg.norm(v) / np.linalg.norm(u)
        cosine = abs(u @ v) / (np.linalg.norm(u) * np.linalg.norm(v))
        shapes = {"111": (1, .5), "100": (1, 0), "110": (np.sqrt(2), 0)}
        hkl = next((h for h, shape in shapes.items() if np.allclose([ratio, cosine], shape, atol=1e-4)), None)
        if not hkl:
            raise ValueError("Expected a primitive fcc (111), (100) or (110) slab")
        a = np.linalg.norm(u) * np.sqrt(2)
        area = np.linalg.norm(np.cross(u, v))
        normal = np.cross(u, v) / area
        heights = np.sort(box.xyz @ normal)
        layers = 1 + np.count_nonzero(np.diff(heights) > .05)
        gap = abs(w @ normal) - np.ptp(heights)
        if layers != n or abs(a-a0) > 1e-4:
            raise ValueError(f"{job.method}: slab does not match the primitive cut of its bulk")
        size = vacuum = ""
    factor = CONVERSION / (2*area)
    return dict(method=job.method, hkl=hkl, a_A=a, at_bulk_a=abs(a-a0) < 1e-4,
                slab_size=size, vacuum_size=vacuum, layers=layers, atoms=n, area_A2=area,
                initial_gap_A=gap, mesh=job.mesh, energy_eV=job.energy,
                gamma_J_m2=(job.energy-n*eb)*factor,
                relaxation_J_m2=(job.start-job.energy)*factor if job.start is not None else "",
                stop=job.stop)


def representative(r):
    if r["method"] == "EAM":
        return r["at_bulk_a"] and (r["slab_size"], r["vacuum_size"]) == (6, 4)
    mesh = "18x13x1" if r["hkl"] == "110" else "18x18x1"
    return (r["layers"] == 8 and abs(r["initial_gap_A"]-15) < .001
            and (r["method"] != "QE" or r["mesh"] == mesh))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def qe_changes(rows):
    result = []
    for h in COLORS:
        points = {(r["layers"], round(r["initial_gap_A"]), int(r["mesh"].split("x")[0])): r["gamma_J_m2"]
                  for r in rows if r["method"] == "QE" and r["hkl"] == h}
        required = [(4,15,18), (6,15,18), (8,15,18), (6,10,18), (6,20,18), (6,15,12), (6,15,24)]
        if all(k in points for k in required):
            thin, mid, thick, near, far, coarse, fine = (points[k] for k in required)
            result.append(dict(hkl=h, layers_4_to_6=mid-thin, layers_6_to_8=thick-mid,
                               vacuum_span=max(near,mid,far)-min(near,mid,far),
                               k_coarse_to_std=mid-coarse, k_std_to_fine=fine-mid))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("--out", type=Path, default=Path("figures"))
    args = parser.parse_args()
    parsed = list(jobs(args.downloads))
    if not parsed:
        parser.error("No supported Cu optimizations found")
    args.out.mkdir(parents=True, exist_ok=True)
    rows, summaries, bulks, inputs = [], [], [], []
    for method in METHOD_STYLE:
        batch = [job for job in parsed if job.method == method]
        if not batch:
            continue
        refs = [(j.energy/len(j.box.xyz), j.bulk_a) for j in batch if j.bulk_a is not None]
        if not refs or not np.allclose(refs, refs[0], rtol=0, atol=1e-5):
            parser.error(f"{method}: include a consistent relaxed bulk reference")
        eb, a0 = refs[0]
        bulks.append(dict(method=method, a_A=a0, energy_eV_atom=eb))
        for bulk, settings in sorted({(j.bulk_a is not None, j.settings) for j in batch}):
            inputs.append(dict(method=method, cell="bulk" if bulk else "slab",
                               settings=" | ".join(settings)))
        print(f"{method} bulk: a = {a0:.7f} Å, energy = {eb:.9f} eV/atom")
        method_rows, selected = {}, {}
        for job in batch:
            if job.bulk_a is not None:
                continue
            r = slab_row(job, eb, a0)
            key = (r["hkl"], round(r["a_A"],4), r["layers"], round(r["initial_gap_A"],3), r["mesh"])
            if key in method_rows and abs(method_rows[key]["gamma_J_m2"]-r["gamma_J_m2"]) > 1e-5:
                parser.error(f"{method}: conflicting values for {key}")
            method_rows[key] = r
            if representative(r):
                if r["stop"] not in ("force tolerance", "bfgs converged"):
                    parser.error(f"{method}: representative slab failed to converge")
                selected[r["hkl"]] = r, job.box
        ordered = [method_rows[k] for k in sorted(method_rows)]
        rows.extend(ordered)
        if method == "EAM" and ordered:
            convergence(ordered, args.out)
        if selected.keys() == COLORS.keys():
            gamma = {h: selected[h][0]["gamma_J_m2"] for h in COLORS}
            summaries.append(shape_summary(gamma, method, args.out))
            if method == "EAM":
                surface_map(selected, args.out)
                for h, (r, box) in selected.items():
                    top_count = sum(np.abs(box.xyz[:, 2]-box.xyz[:, 2].max()) < .05)
                    print(f"EAM ({h}): {r['energy_eV']:.7f} eV, {r['area_A2']:.5f} Å², "
                          f"gamma {r['gamma_J_m2']:.6f} J/m², relaxation {r['relaxation_J_m2']:.6f} J/m², "
                          f"top density {top_count/r['area_A2']:.6f} atoms/Å²")
    write_csv(args.out / "bulk.csv", bulks)
    write_csv(args.out / "job_inputs.csv", inputs)
    if rows:
        write_csv(args.out / "surface_energies.csv", rows)
        changes = qe_changes(rows)
        if changes:
            write_csv(args.out / "qe_convergence.csv", changes)
    if summaries:
        write_csv(args.out / "comparison.csv", summaries)
        if len(summaries) > 1:
            plot_margins(summaries, args.out)
        for r in summaries:
            print(f"{r['method']}: margin {r['margin']:+.6f} J/m², {{110}} area {r['area_pct_110']:.3f}%")
        # Quoted reference values are kept separate from the calculated rows.
        references = []
        for source, values in [
            ("Patra et al., Table 2, PBE", (1.33, 1.48, 1.63)),
            ("NIST IPR, Mishin Cu ipr1, fcc", (1.23946, 1.34525, 1.47539)),
        ]:
            g111, g100, g110 = values
            references.append(dict(source=source, **{f"gamma_{h}": g for h, g in zip(COLORS, values)},
                                   ratio_100_111=g100/g111, ratio_110_111=g110/g111,
                                   margin=min(np.sqrt(2)*g100, np.sqrt(1.5)*g111)-g110))
        write_csv(args.out / "references.csv", references)


if __name__ == "__main__":
    main()

"""Read Fe SCF job downloads and compare compressed bcc and hcp iron.

Usage: python analyze_fe.py DOWNLOAD_DIRECTORY --out results
Requires Python 3.10+, NumPy and Matplotlib.
"""
import argparse
import csv
import itertools
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from numpy.polynomial import Polynomial

RY_EV = 13.605693123
BOHR_A = 0.529177210903
EV_A3_GPA = 160.2176634
POTENTIALS = {"Fe.pbe-spn-kjpaw_psl.1.0.0.UPF": "PAW",
              "Fe.pbe-spn-rrkjus_psl.1.0.0.UPF": "USPP"}
PHASE_A = (2.68, 2.72, 2.76, 2.80, 2.83, 2.86, 2.90)
HCP_V = (9.4, 9.7, 10.0, 10.3, 10.6, 10.9)
RATIOS = (1.53, 1.58, 1.63)
MAIN_WIDTH_RY = 0.02
COLORS = {"FM": "#136f86", "NM": "#b45523"}
OUT = "QuloudJob.scf.out"
INP = "QuloudJob.scf.in"


@dataclass(frozen=True)
class Point:
    pp: str
    phase: str
    ecutwfc_Ry: float
    ecutrho_Ry: float
    width_Ry: float
    nat: int
    k: int  # kx = ky
    kz: int
    ca: float | None
    spin: str
    start: float
    a_A: float
    v_A3_atom: float
    e_Ry_atom: float
    p_GPa: float
    m_muB_atom: float
    wall_s: float
    nbnd: int


def job_files(path):
    """Read only the SCF files in each output folder. Job IDs can be arbitrary."""
    for archive in sorted(path.rglob("*.zip")):
        with ZipFile(archive) as z:
            names = set(z.namelist())
            for member in sorted(names):
                name = PurePosixPath(member)
                if name.name == OUT:
                    inp = str(name.with_name(INP))
                    if inp not in names:
                        raise ValueError(f"{archive}/{member}: missing {INP}")
                    yield f"{archive}/{member}", z.read(inp).decode(), z.read(member).decode()
    for out in sorted(path.rglob(OUT)):
        yield str(out), out.with_name(INP).read_text(), out.read_text()


def number(pattern, text):
    match = re.search(pattern, text, re.MULTILINE)
    if not match:
        raise ValueError(f"missing field {pattern}")
    return float(match[1])


def parse(inp, out):
    species = re.search(r"^\s*Fe\s+[.\d]+\s+(\S+\.UPF)\s*$", inp, re.M)
    if not species or species[1] not in POTENTIALS or not re.search(r"calculation\s*=\s*['\"]scf['\"]", inp, re.I):
        return None
    if "JOB DONE." not in out or "convergence has been achieved" not in out:
        raise ValueError("SCF did not converge or finish")
    if species[1] not in out:
        raise ValueError("Fe pseudopotential in input does not match the SCF output")
    nat = int(number(r"number of atoms/cell\s*=\s*(\d+)", out))
    if nat not in (1, 2) or number(r"number of atomic types\s*=\s*(\d+)", out) != 1:
        return None
    axes = np.array([line.split() for line in re.findall(r"^\s*a\([123]\)\s*=\s*\(([^)]+)\)", out, re.M)], float)
    if axes.shape != (3, 3):
        return None
    metric = axes @ axes.T
    metric /= metric[0, 0]
    ca = None
    if nat == 1:
        if not np.allclose(metric, (4*np.eye(3) - 1)/3, atol=2e-5):
            return None
        phase = "bcc"
    else:
        pos = re.search(r"ATOMIC_POSITIONS\s*[{(]?crystal[})]?\s*\n\s*(Fe[^\n]+)\n\s*(Fe[^\n]+)", inp, re.I)
        if not pos:
            return None
        delta = np.array(pos[2].split()[1:4], float) - np.array(pos[1].split()[1:4], float)
        if np.allclose(metric, np.eye(3), atol=2e-5) and np.allclose(delta % 1, .5, atol=1e-5):
            phase = "bcc"
        else:
            ratio = np.sqrt(metric[2, 2])
            hexagonal = [[1, -.5, 0], [-.5, 1, 0], [0, 0, ratio**2]]
            if not np.allclose(metric, hexagonal, atol=2e-5):
                return None
            if not any(np.allclose((sign*delta) % 1, [2/3, 1/3, .5], atol=1e-5) for sign in (1, -1)):
                return None
            phase = "hcp"
            ca = ratio
    grid = re.search(r"K_POINTS\s*[{(]?automatic[})]?\s*\n\s*([\d \t]+)", inp, re.I)
    if not grid:
        return None
    mesh = list(map(int, grid[1].split()))
    if len(mesh) != 6 or mesh[0] != mesh[1] or any(mesh[3:]) or (phase == "bcc" and mesh[2] != mesh[0]):
        return None
    wfc = number(r"kinetic-energy cutoff\s*=\s*([\d.]+)", out)
    rho = number(r"charge density cutoff\s*=\s*([\d.]+)", out)
    if ("Marzari-Vanderbilt smearing" not in out or not re.search(r"Exchange-correlation=\s*(?:PBE\b|SLA\s+PW\s+PBX\s+PBC\b)", out)
            or (wfc, rho) not in ((71, 496), (100, 800))):
        return None
    width = number(r"width \(Ry\)=\s*([\d.]+)", out)
    if width not in (MAIN_WIDTH_RY, .010, .005):
        return None
    spin = "FM" if re.search(r"\bnspin\s*=\s*2\b", inp, re.I) else "NM"
    if re.search(r"\bnoncolin\s*=\s*\.true\.", inp, re.I):
        return None
    v = number(r"unit-cell volume\s*=\s*([\d.]+)", out)*BOHR_A**3/nat
    final = out.rsplit("\n!", 1)
    if len(final) != 2:
        raise ValueError("missing final SCF energy")
    e = number(r"^\s*total energy\s*=\s*([-\d.]+) Ry", final[1])/nat
    p = number(r"total\s+stress[^\n]+P=\s*([-\d.]+)", final[1])/10
    m = number(r"total magnetization\s*=\s*([-\d.]+)", final[1])/nat if spin == "FM" else 0.
    start = number(r"starting_magnetization\s*\(\s*1\s*\)\s*=\s*([-\d.]+)", inp.lower()) if spin == "FM" else 0.
    wall = re.search(r"^\s*PWSCF\s*:[^\n]*?CPU\s+([^\n]+?)\s+WALL", out, re.M)
    if not wall:
        raise ValueError("missing PWSCF wall time")
    seconds = sum(float(n)*{"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
                  for n, unit in re.findall(r"([\d.]+)\s*([dhms])", wall[1]))
    a = (2*v)**(1/3) if phase == "bcc" else (4*v/(np.sqrt(3)*ca))**(1/3)
    nbnd = int(number(r"number of Kohn-Sham states\s*=\s*(\d+)", out))
    return Point(POTENTIALS[species[1]], phase, wfc, rho, width, nat, mesh[0], mesh[2], ca,
                 spin, start, a, v, e, p, m, seconds, nbnd)


def write_table(path, rows):
    if not rows:
        path.unlink(missing_ok=True)
    else:
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


@dataclass
class EOS:
    poly: Polynomial             # E - reference (eV/atom), x = V^(-2/3)
    reference: float
    volume: float
    bulk: float
    interval: tuple
    residual_meV: float

    def energy(self, v):
        return self.reference + self.poly(v**(-2/3))

    def pressure(self, v):
        return (2/3)*EV_A3_GPA*self.poly.deriv()(v**(-2/3))*v**(-5/3)

    def volume_at(self, pressure):
        pressure = np.asarray(pressure)
        lo, hi = self.interval
        if np.any(pressure < self.pressure(hi)) or np.any(pressure > self.pressure(lo)):
            raise ValueError("pressure outside the fitted volumes")
        for _ in range(50):
            mid = (lo+hi)/2
            compress = self.pressure(mid) < pressure
            lo, hi = np.where(compress, lo, mid), np.where(compress, mid, hi)
        return (lo + hi)/2

    def enthalpy(self, pressure):
        v = self.volume_at(pressure)
        return self.energy(v) + pressure*v/EV_A3_GPA


def fit(v, energy_Ry):
    v = np.asarray(v)
    e = np.asarray(energy_Ry)*RY_EV
    x = v**(-2/3)
    poly = Polynomial.fit(x, e-e.min(), 3)
    minima = [r.real for r in poly.deriv().roots() if abs(r.imag) < 1e-10
              and x.min() < r.real < x.max() and poly.deriv(2)(r.real) > 0]
    if len(minima) != 1:
        raise ValueError("no unique energy minimum bracketed by the data")
    x0, = minima
    v0 = x0**(-1.5)
    b0 = (4/9)*x0**2/v0*poly.deriv(2)(x0)*EV_A3_GPA
    return EOS(poly, e.min(), v0, b0, (v.min(), v.max()), max(abs(poly(x)-(e-e.min())))*1000)


def draw_cell(dest):
    fig = plt.figure(figsize=(3.5, 3.1), layout="constrained")
    ax = fig.add_subplot(projection="3d")
    corners = list(itertools.product((0, 1), repeat=3))
    for i, j in itertools.combinations(corners, 2):
        if np.sum(np.abs(np.subtract(i,j))) == 1:
            ax.plot(*zip(i,j), color="#758289", lw=1.4)
    ax.scatter(*zip(*corners), color=COLORS["FM"], s=84, depthshade=False)
    ax.scatter(.5,.5,.5, color=COLORS["FM"], s=105)
    ax.text(.5,-.15,-.13, "$a$", fontsize=15)
    ax.set_box_aspect((1,1,1))
    ax.view_init(16,-64)
    ax.set_axis_off()
    fig.savefig(dest/"bcc_cell.png", dpi=180, bbox_inches="tight", pad_inches=.03)
    plt.close(fig)


def plot_series(points, primary, fits, dest):
    fig, (wide, zoom) = plt.subplots(2, 1, figsize=(5.8, 5.8), layout="constrained")
    baseline = min(p.e_Ry_atom for p in primary)*RY_EV
    for spin in ("FM", "NM"):
        series = [p for p in primary if p.spin == spin]
        marker = "o" if spin == "FM" else "s"
        for ax in (wide, zoom):
            view = [p for p in series if ax is wide or round(p.a_A, 4) >= 2.70]
            if view:
                ax.plot([p.v_A3_atom for p in view], [p.e_Ry_atom*RY_EV-baseline for p in view],
                        marker=marker, ms=4, linestyle="-" if ax is wide else "none",
                        lw=1, color=COLORS[spin], label=spin)
        if spin in fits:
            volumes = np.linspace(*fits[spin].interval, 150)
            zoom.plot(volumes, fits[spin].energy(volumes)-baseline, color=COLORS[spin])
    for ax in (wide, zoom):
        ax.set(xlabel="Volume (Å³/atom)", ylabel="Relative energy (eV/atom)")
    wide.legend(loc="lower center", bbox_to_anchor=(.5, 1), ncol=2, frameon=False)
    fig.savefig(dest/"energy.png", dpi=180)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 3.6), layout="constrained")
    for nat, k, start, marker, color in [(1, 12, .4, "o", COLORS["FM"]), (2, 10, .2, "s", "#694f90"),
                                         (1, 18, .4, "^", "#b45523"), (1, 24, .4, "+", "#232323")]:
        fm = [p for p in points if (p.nat,p.k,p.spin,p.start) == (nat,k,"FM",start)]
        if k in (18, 24):
            fm = [p for p in fm if round(p.a_A, 4) == 2.35]
        if not fm:
            continue
        fm.sort(key=lambda p:p.p_GPa)
        if k == 12:
            connected = [p for p in fm if round(p.a_A, 4) >= 2.35]
            ax.plot([p.p_GPa for p in connected], [p.m_muB_atom for p in connected], lw=1.3, color=color)
        ax.plot([p.p_GPa for p in fm], [p.m_muB_atom for p in fm],
                linestyle="none", marker=marker, ms=8 if k == 24 else 5,
                color=color, markerfacecolor="white" if nat == 2 else color,
                label=f"{nat} Fe, {k}×{k}×{k}")
    ax.set(xlabel="Pressure from SCF stress (GPa)", ylabel=r"Spin moment ($\mu_B$/atom)", ylim=(-.06,None))
    if ax.lines:
        ax.legend(loc="lower center", bbox_to_anchor=(.5,1), ncol=2, frameon=False)
    fig.savefig(dest/"moment.png", dpi=180)
    plt.close(fig)


def analyze_bcc(points, dest):
    bcc = [p for p in points if p.pp == "PAW" and p.phase == "bcc"]
    standard = [p for p in bcc if p.ecutwfc_Ry == 71]
    primary = [p for p in standard if p.nat == 1 and p.k == 12 and (p.spin == "NM" or p.start == .4)]
    pairs = []
    for a, group in itertools.groupby(primary, key=lambda p:round(p.a_A, 4)):
        by_spin = {p.spin:p for p in group}
        if len(by_spin) == 2:
            fm, nm = by_spin["FM"], by_spin["NM"]
            pairs.append(dict(a_A=a, v_A3_atom=fm.v_A3_atom, m_muB_atom=fm.m_muB_atom,
                              p_FM_GPa=fm.p_GPa, FM_minus_NM_meV_atom=(fm.e_Ry_atom-nm.e_Ry_atom)*RY_EV*1000))
    write_table(dest/"pairs.csv", pairs)
    fits, rows = {}, []
    for lo in (2.70, 2.75):
        fit_a = [a for a in (2.70, 2.75, 2.80, 2.83, 2.85, 2.90) if a >= lo]
        for spin in ("FM","NM"):
            window = [p for p in primary if p.spin == spin and round(p.a_A, 4) in fit_a]
            if len(window) != len(fit_a):
                continue
            model = fit([p.v_A3_atom for p in window], [p.e_Ry_atom for p in window])
            if lo==2.70:
                fits[spin] = model
            zero_a = None
            for left, right in zip(window, window[1:]):
                if left.p_GPa >= 0 > right.p_GPa:
                    zero_a = left.a_A + left.p_GPa*(right.a_A-left.a_A)/(left.p_GPa-right.p_GPa)
                    break
            rows.append(dict(spin=spin, a_pressure_zero_A=zero_a, a_min_A=lo, a_max_A=2.9, n=len(window),
                             a0_A=(2*model.volume)**(1/3), v0_A3_atom=model.volume,
                             B0_GPa=model.bulk, max_residual_meV_atom=model.residual_meV))
    write_table(dest/"eos.csv", rows)
    pressures = []
    if "FM" in fits:
        model = fits["FM"]
        for p in bcc:
            if ((p.nat, p.k, p.spin, p.start) == (1, 12, "FM", .4)
                    and model.interval[0] <= p.v_A3_atom <= model.interval[1]):
                eos_pressure = model.pressure(p.v_A3_atom)
                pressures.append(dict(a_A=p.a_A, ecutwfc_Ry=p.ecutwfc_Ry, ecutrho_Ry=p.ecutrho_Ry,
                                      p_stress_GPa=p.p_GPa, p_eos_71_496_GPa=eos_pressure,
                                      stress_minus_eos_GPa=p.p_GPa-eos_pressure))
    write_table(dest/"pressure_checks.csv", pressures)
    enthalpies = []
    if len(fits) == 2:
        for p in (0.,15.):
            if all(f.pressure(f.interval[0]) >= p >= f.pressure(f.interval[1]) for f in fits.values()):
                delta = fits["FM"].enthalpy(p)-fits["NM"].enthalpy(p)
                enthalpies.append(dict(P_GPa=p, bcc_FM_minus_NM_meV_atom=delta*1000))
    write_table(dest/"enthalpy.csv", enthalpies)
    plt.rcParams.update({"font.size": 13, "legend.fontsize": 11, "xtick.labelsize": 11, "ytick.labelsize": 11})
    draw_cell(dest)
    if primary:
        plot_series(standard, primary, fits, dest)
    else:
        for name in ("energy.png", "moment.png"):
            (dest/name).unlink(missing_ok=True)


def phase_crossing(hcp, bcc, offset_meV):
    """Locate the enthalpy crossing without extrapolating either phase."""
    def difference(pressure):
        return 1000*(hcp.enthalpy(pressure) - bcc.enthalpy(pressure)) + offset_meV

    low = max(0., hcp.pressure(hcp.interval[1]), bcc.pressure(bcc.interval[1]))
    high = min(hcp.pressure(hcp.interval[0]), bcc.pressure(bcc.interval[0]))
    if high <= low:
        raise ValueError("The fits have no common positive-pressure interval")
    pressures = np.linspace(low, high, 201)
    differences = difference(pressures)
    brackets = np.flatnonzero(np.diff(np.signbit(differences)))
    if len(brackets) != 1 or differences[0] <= 0:
        raise ValueError("No unique bcc-to-hcp crossing inside the fitted volumes")
    index, = brackets
    left, right = pressures[index:index+2]
    for _ in range(35):
        mid = (left+right)/2
        if difference(mid) > 0:
            left = mid
        else:
            right = mid
    return pressures, differences, (left+right)/2


def phase_curves(points, dest):
    """Fit only complete volume/shape series. All enthalpies are per atom."""
    curves, summaries, ratios, k_checks = [], [], [], []
    for pp in ("PAW", "USPP"):
        series = [p for p in points if p.pp == pp and p.ecutwfc_Ry == 71]
        hcp = {(round(p.v_A3_atom, 3), round(p.ca, 4), p.k, p.kz): p
               for p in series if p.phase == "hcp" and p.spin == "NM"}
        bcc = {(round(p.a_A, 4), p.k, p.spin): p for p in series
               if p.phase == "bcc" and p.nat == 1 and (p.start == .4 or p.spin == "NM")}
        shifts = {}
        for phase, coarse, fine in [
            ("hcp", hcp.get((10., 1.58, 18, 12)), hcp.get((10., 1.58, 24, 16))),
            ("bcc", bcc.get((2.80, 18, "FM")), bcc.get((2.80, 24, "FM"))),
        ]:
            if coarse is not None and fine is not None:
                shifts[phase] = (fine.e_Ry_atom - coarse.e_Ry_atom)*RY_EV*1000
                k_checks.append(dict(pp=pp, phase=phase, fine_minus_coarse_meV_atom=shifts[phase]))
        optimized, fixed = {}, {}
        for v in HCP_V:
            if not all((v, r, 18, 12) in hcp for r in RATIOS):
                continue
            energies = np.array([hcp[v, r, 18, 12].e_Ry_atom for r in RATIOS])
            poly = Polynomial.fit(RATIOS, energies - energies.min(), 2)
            roots = poly.deriv().roots()
            if (np.argmin(energies) != 1 or len(roots) != 1
                    or not RATIOS[0] < roots[0] < RATIOS[-1]):
                raise ValueError(f"{pp} hcp V={v}: extend the c/a scan")
            ca, = roots
            optimized[v] = energies.min() + poly(ca)
            fixed[v] = energies[1]
            ratios.append(dict(pp=pp, v_A3_atom=v, ca=ca, e_Ry_atom=optimized[v]))
        if len(optimized) != len(HCP_V) or not all((a, 18, "FM") in bcc for a in PHASE_A):
            continue

        def bcc_fit(axes, spin):
            selected = [bcc[a, 18, spin] for a in axes]
            return fit([p.v_A3_atom for p in selected], [p.e_Ry_atom for p in selected])

        fm = bcc_fit(PHASE_A, "FM")
        nm = bcc_fit(PHASE_A, "NM") if all((a, 18, "NM") in bcc for a in PHASE_A) else None
        hcp_model = fit(HCP_V, list(optimized.values()))
        models = [("main", hcp_model, fm, 0.)]
        if pp == "PAW":
            inner_v = HCP_V[1:-1]
            models.extend([
                ("fixed_ca_1.58", fit(HCP_V, list(fixed.values())), fm, 0.),
                ("inner_hcp", fit(inner_v, [optimized[v] for v in inner_v]), fm, 0.),
                ("inner_bcc", hcp_model, bcc_fit(PHASE_A[1:-1], "FM"), 0.),
            ])
            if len(shifts) == 2:
                models.append(("constant_k_offsets", hcp_model, fm, shifts["hcp"]-shifts["bcc"]))
        fm_points = [bcc[a, 18, "FM"] for a in PHASE_A]
        for variant, h, b, offset in models:
            grid, dh, cross = phase_crossing(h, b, offset)
            v_bcc = b.volume_at(cross)
            a_cross = (2*v_bcc)**(1/3)
            moment = np.interp(a_cross, [p.a_A for p in fm_points], [p.m_muB_atom for p in fm_points])
            summaries.append(dict(pp=pp, variant=variant, crossing_GPa=cross,
                                  H_hcp_minus_FM_at_0_meV_atom=dh[0] if grid[0] == 0 else "",
                                  V_hcp_at_cross_A3_atom=h.volume_at(cross),
                                  V_bcc_at_cross_A3_atom=v_bcc, a_bcc_at_cross_A=a_cross,
                                  m_bcc_at_cross_muB_atom=moment))
            if variant == "main":
                for p, value in zip(grid, dh):
                    vs_nm = ""
                    if nm and nm.pressure(nm.interval[1]) <= p <= nm.pressure(nm.interval[0]):
                        vs_nm = 1000*(h.enthalpy(p) - nm.enthalpy(p))
                    curves.append(dict(pp=pp, P_GPa=p, hcp_NM_minus_bcc_FM_meV_atom=value,
                                       hcp_NM_minus_bcc_NM_meV_atom=vs_nm))
    write_table(dest/"phase_summary.csv", summaries)
    write_table(dest/"phases.csv", curves)
    write_table(dest/"hcp_axis_ratio.csv", ratios)
    write_table(dest/"k_checks.csv", k_checks)
    plot_enthalpy(curves, summaries, dest/"phase_enthalpy.png")


def plot_enthalpy(curves, summaries, figure):
    if not curves:
        figure.unlink(missing_ok=True)
        return
    fig, ax = plt.subplots(figsize=(6, 3.8), layout="constrained")
    ax.axhline(0, color=".45", lw=.9)
    for pp, color, style, marker in [("PAW", "#136f86", "-", "o"), ("USPP", "#5b5863", "--", "s")]:
        rows = [r for r in curves if r["pp"] == pp]
        if rows:
            ax.plot([r["P_GPa"] for r in rows], [r["hcp_NM_minus_bcc_FM_meV_atom"] for r in rows],
                    color=color, linestyle=style, label=pp)
            cross = next(r["crossing_GPa"] for r in summaries if r["pp"] == pp and r["variant"] == "main")
            ax.plot(cross, 0, marker=marker, color=color)
            ax.annotate(f"{cross:.1f}", (cross, 0), xytext=(0, 9), textcoords="offset points",
                        ha="left", color=color)
    ax.set(xlabel="Pressure (GPa)", ylabel=r"$H_{\rm hcp,NM}-H_{\rm bcc,FM}$ (meV/atom)")
    ax.legend(loc="lower center", bbox_to_anchor=(.5, 1), ncol=2, frameon=False)
    fig.savefig(figure, dpi=180)
    plt.close(fig)


def fixed_structure_checks(points, dest):
    pairs = {}
    for p in points:
        match_bcc = (p.phase == "bcc" and p.nat == 1 and p.spin == "FM"
                     and p.start == .4 and round(p.a_A, 4) == 2.83)
        match_hcp = (p.phase == "hcp" and p.spin == "NM" and (p.k, p.kz) in ((12, 8), (18, 12))
                     and round(p.v_A3_atom, 3) == 10.3 and round(p.ca, 4) == 1.58)
        if match_bcc or match_hcp:
            condition = (p.pp, p.ecutwfc_Ry, p.ecutrho_Ry, p.k, p.width_Ry)
            pairs.setdefault(condition, {})[p.phase] = p
    cutoff, smearing = [], []
    for (pp, wfc, rho, k, width), pair in sorted(pairs.items()):
        if len(pair) != 2:
            continue
        bcc, hcp = pair["bcc"], pair["hcp"]
        delta_e = (hcp.e_Ry_atom - bcc.e_Ry_atom)*RY_EV*1000
        if k == 12 and width == MAIN_WIDTH_RY:
            cutoff.append(dict(pp=pp, ecutwfc_Ry=wfc, ecutrho_Ry=rho, E_hcp_minus_bcc_meV_atom=delta_e))
        if (pp, wfc, rho, k) == ("PAW", 71, 496, 18):
            smearing.append(dict(width_Ry=width, E_hcp_minus_bcc_meV_atom=delta_e, hcp_nbnd=hcp.nbnd))
    write_table(dest/"cutoff_checks.csv", cutoff)
    write_table(dest/"smearing_checks.csv", sorted(smearing, key=lambda r: -r["width_Ry"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("--out", type=Path, default=Path("fe_results"))
    args = parser.parse_args()
    unique = {}
    for name, inp, out in job_files(args.downloads):
        try:
            p = parse(inp, out)
        except ValueError as exc:
            sys.exit(f"{name}: {exc}")
        if p is None:
            print(f"Skipping other calculation: {name}", file=sys.stderr)
            continue
        key = (p.pp, p.phase, p.ecutwfc_Ry, round(p.a_A, 4), p.ca, p.nat, p.k, p.kz, p.spin, p.start, p.width_Ry)
        if key in unique and unique[key] != p:
            sys.exit(f"Two runs for the same condition {key}. Analyze separate folders.")
        unique[key] = p
    if not unique:
        sys.exit("No matching completed Fe SCF jobs found.")
    points = [unique[k] for k in sorted(unique)]
    args.out.mkdir(parents=True, exist_ok=True)
    write_table(args.out/"points.csv", [asdict(p) for p in points])
    groups = {}
    for p in points:
        group = (p.pp, p.phase, p.ecutwfc_Ry, p.ecutrho_Ry, p.nat, p.k, p.kz, p.spin, p.width_Ry)
        groups.setdefault(group, []).append(p.wall_s)
    timings = []
    for (pp, phase, wfc, rho, nat, k, kz, spin, width), times in sorted(groups.items()):
        timings.append(dict(pp=pp, phase=phase, ecutwfc_Ry=wfc, ecutrho_Ry=rho, nat=nat,
                            k=k, kz=kz, spin=spin, width_Ry=width, n=len(times), min_s=min(times),
                            max_s=max(times), total_s=round(sum(times), 2)))
    write_table(args.out/"timing.csv", timings)
    main_series = [p for p in points if p.width_Ry == MAIN_WIDTH_RY]
    analyze_bcc(main_series, args.out)
    phase_curves(main_series, args.out)
    fixed_structure_checks(points, args.out)
    print(f"{len(points)} SCF jobs. Results in {args.out}")


if __name__ == "__main__":
    main()

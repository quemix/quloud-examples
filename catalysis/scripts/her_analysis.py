"""Hydrogen adsorption on fcc(111) metals (article 1, EX-022) from Quloud QE outputs.

Reads output directories or Quloud's bulk-download ZIPs (one ZIP per job, named by Job ID). Jobs are recognised
by their content (calculation type, species), never by file or job names:
  bulk : vc-relax of a one-atom cell           -> conventional fcc lattice constant a_fcc
  h2   : only H atoms                          -> reference E(H2)
  slab : a metal slab with 0 or 1 H atom       -> E(slab), E(slab+H), adsorption site of the relaxed H
"""
import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import numpy as np

RY_EV = 13.605693122994
BOHR_A = 0.529177210903
MAX_P_KBAR = 1.0  # vc-relax: largest final |pressure| accepted when BFGS stops without converging
SITE_TOL_A = 0.6  # lateral distance below which H counts as "above" an atom
# QE prints PBE taken from the pseudopotential by its parts ('SLA PW PBX PBC') and an input_dft by its name, so the
# functional is recognised by QE's index set (XClib/qe_dft_list.f90): RPBE = sla+pw+hhnx+pbc (Hammer, Hansen, Norskov).
XC_NAMES = {(1, 4, 3, 4, 0, 0, 0): 'PBE', (1, 4, 44, 4, 0, 0, 0): 'RPBE'}


@dataclass
class Job:
    kind: str
    metal: str | None
    n_h: int
    energy_eV: float
    cell: np.ndarray        # rows = lattice vectors, Angstrom
    species: list
    frac: np.ndarray        # final fractional coordinates
    a_fcc: float | None
    magnetization: float | None
    source: str
    note: str = ''          # how a relaxation that QE did not mark 'bfgs converged' was accepted
    phonon: 'Phonon | None' = None   # set for Quloud phonon workflows (output has QuloudJob.dyn1)
    xc: str = 'PBE'         # functional, from QE's 'Exchange-correlation=' indices (XC_NAMES)

    @property
    def spin_polarized(self):
        return self.magnetization is not None   # pw.x prints 'total magnetization' only for nspin = 2


@dataclass
class Phonon:
    freqs_cm: list          # Gamma-point frequencies (cm^-1; negative = imaginary)
    modes: np.ndarray       # eigenvectors, (n_modes, n_atoms, 3) complex, as written in QuloudJob.dyn1
    fc: np.ndarray          # force constants at Gamma, (n_atoms, n_atoms, 3, 3), Ry/bohr^2 (real part)
    mass: np.ndarray        # atomic masses in QE's Rydberg units (amu x 911.444)


def _positions(block):
    species, frac = [], []
    for line in block.strip().splitlines():
        f = line.split()
        if len(f) < 4:
            break
        species.append(f[0])
        frac.append([float(x) for x in f[1:4]])
    return species, np.array(frac)


def read_job(read, source=''):
    """read(name) -> bytes for a file of one output directory. Returns None if it is not a QE pw.x job."""
    try:
        inp = read('QuloudJob.scf.in').decode()
        text = read('QuloudJob.scf.out').decode(errors='replace')
        status = json.loads(read('QuloudJob.exit_status.json'))
    except KeyError:
        return None
    calc = re.search(r"calculation\s*=\s*'([\w-]+)'", inp)[1]
    if status.get('code') != 'QE_SUCCESS' or 'JOB DONE' not in text:
        raise ValueError(f'{source}: QE did not finish ({status})')
    if 'convergence NOT achieved' in text:  # pw.x stops after electron_maxstep but still exits normally
        raise ValueError(f'{source}: SCF not converged (exit status {status.get("code")})')
    note = ''
    if calc in ('relax', 'vc-relax') and 'bfgs converged' not in text:
        # QE's BFGS stops with 'history already reset at previous step: exiting' when the energy can no longer
        # decrease at numerical precision. For vc-relax, accept it if the final pressure is small (|P| <= 1 kbar
        # shifts a by ~1e-4 of its value for these metals); report it in `note`.
        p = re.findall(r'P=\s*(-?[\d.]+)', text)
        if (calc == 'vc-relax' and 'history already reset at previous step: exiting' in text and p
                and abs(float(p[-1])) <= MAX_P_KBAR):
            note = f'bfgs stopped at numerical precision; final P = {float(p[-1])} kbar'
        else:
            raise ValueError(f'{source}: relaxation not converged')
    energies = re.findall(r'^!\s+total energy\s*=\s*([-\d.]+) Ry', text, re.M)
    alat = float(re.search(r'lattice parameter \(alat\)\s*=\s*([\d.]+)', text)[1]) * BOHR_A
    axes = re.findall(r'^\s*a\([123]\) = \( *([^()]+?) *\)', text, re.M)[:3]
    cell = np.array([[float(x) for x in v.split()] for v in axes]) * alat
    if 'Begin final coordinates' in text:
        final = text.split('Begin final coordinates')[-1].split('End final coordinates')[0]
        cp = re.search(r'CELL_PARAMETERS \(alat=\s*([\d.]+)\)\s*\n((?:\s*[-\d.]+\s+[-\d.]+\s+[-\d.]+\s*\n){3})', final)
        if cp:
            cell = np.array([[float(x) for x in l.split()] for l in cp[2].strip().splitlines()]) \
                * float(cp[1]) * BOHR_A
        species, frac = _positions(re.search(r'ATOMIC_POSITIONS \(crystal\)\s*\n(.*)', final, re.S)[1])
    else:
        species, frac = _positions(re.search(r'ATOMIC_POSITIONS\s*[{(]crystal[})]\s*\n(.*?)(?:K_POINTS|\Z)',
                                             inp, re.S)[1])
    if len(species) != int(re.search(r'number of atoms/cell\s*=\s*(\d+)', text)[1]):
        raise ValueError(f'{source}: inconsistent atom count')
    metals = sorted(set(species) - {'H'})
    if len(metals) > 1:
        raise ValueError(f'{source}: more than one metal {metals}')
    metal = metals[0] if metals else None
    n_h = species.count('H')
    if calc == 'vc-relax' and len(species) == 1:
        kind = 'bulk'
    elif metal is None:
        kind = 'h2'
    else:
        kind = 'slab'
    a_fcc = float(np.linalg.norm(cell[0])) * 2 ** 0.5 if kind == 'bulk' else None
    m = re.findall(r'total magnetization\s*=\s*(-?[\d.]+)', text)
    try:
        phonon = read_dyn(read('QuloudJob.dyn1').decode(), len(species))
    except (KeyError, FileNotFoundError):
        phonon = None
    xc_ids = tuple(int(x) for x in re.search(r'Exchange-correlation\s*=.*\n\s*\(([\d\s]+)\)', text)[1].split())
    xc = XC_NAMES.get(xc_ids, ' '.join(map(str, xc_ids)))
    return Job(kind, metal, n_h, float(energies[-1]) * RY_EV, cell, species, frac, a_fcc,
               float(m[-1]) if m else None, source, note, phonon, xc)


def read_dyn(text, nat):
    """Gamma-point force constants, masses, and ph.x's own frequencies/eigenvectors from a fildyn file."""
    head = text.splitlines()
    ntyp = int(head[2].split()[0])
    tmass = {int(l.split()[0]): float(l.split()[-1]) for l in head[3:3 + ntyp]}
    mass = np.array([tmass[int(l.split()[1])] for l in head[3 + ntyp:3 + ntyp + nat]])
    mat = text.split('Dynamical  Matrix in cartesian axes')[1].split('Diagonalizing')[0]
    fc = np.zeros((nat, nat, 3, 3))
    rows = mat.splitlines()
    for k, line in enumerate(rows):
        ij = line.split()
        if len(ij) == 2 and all(x.isdigit() for x in ij):
            i, j = int(ij[0]) - 1, int(ij[1]) - 1
            for a in range(3):
                v = [float(x) for x in rows[k + 1 + a].split()]
                fc[i, j, a] = v[0::2]
    block = text.split('Diagonalizing the dynamical matrix')[-1]
    freqs, modes = [], []
    lines = block.splitlines()
    for i, line in enumerate(lines):
        f = re.match(r'\s*freq \(\s*\d+\)\s*=.*=\s*(-?[\d.]+) \[cm-1\]', line)
        if f:
            freqs.append(float(f[1]))
            vec = []
            for row in lines[i + 1:i + 1 + nat]:
                v = [float(x) for x in row.strip().strip('()').split()]
                vec.append([complex(v[0], v[1]), complex(v[2], v[3]), complex(v[4], v[5])])
            modes.append(vec)
    if not freqs:
        raise ValueError('no frequencies in QuloudJob.dyn1')
    return Phonon(freqs, np.array(modes), fc, mass)


RY_CM = 109737.31568160  # 1 Ry in cm^-1


def block_freqs(ph, atoms):
    """Harmonic frequencies (cm^-1) of the given atoms with all other atoms held fixed: eigenvalues of the
    mass-scaled force-constant block of those atoms (negative = imaginary)."""
    idx = [3 * i + a for i in atoms for a in range(3)]
    n = len(ph.mass)
    fc = ph.fc.transpose(0, 2, 1, 3).reshape(3 * n, 3 * n)[np.ix_(idx, idx)]
    m = np.repeat(ph.mass[atoms], 3)
    d = fc / np.sqrt(np.outer(m, m))
    w2 = np.linalg.eigvalsh(0.5 * (d + d.T))
    return sorted(float(np.sign(x) * np.sqrt(abs(x)) * RY_CM) for x in w2)


CM_EV = 1.239841984e-4  # h c x 1 cm^-1 in eV
H_WEIGHT = 0.9          # a mode is an H vibration if this share of its eigenvector norm is on H atoms


def h_modes(job):
    """Frequencies (cm^-1) of the H vibrations.
    slab: the adsorbed H with the metal atoms held fixed (H-H force-constant block / m_H; valid for both the
          full ph.x run and the nat_todo run that displaces only H). The metal is ~200 times heavier.
    h2:   the stretch, i.e. the highest mode of the full 6x6 matrix (the other five are translations and
          rotations, ideally zero)."""
    ph = job.phonon
    if job.kind == 'h2':
        return [max(block_freqs(ph, list(range(len(job.species)))))]
    return block_freqs(ph, [i for i, s in enumerate(job.species) if s == 'H'])


def coupled_h_modes(job):
    """ph.x's own modes (full diagonalisation, metal free to move) whose eigenvector norm is mostly on H.
    Only meaningful for the full run (without nat_todo)."""
    ph = job.phonon
    is_h = np.array([s == 'H' for s in job.species])
    out = []
    for f, v in zip(ph.freqs_cm, ph.modes):
        w = (np.abs(v) ** 2).sum(axis=1)
        if w[is_h].sum() / w.sum() > H_WEIGHT:
            out.append(f)
    return out


def zpe_eV(freqs_cm):
    """Harmonic zero-point energy 1/2 sum h c nu (eV). Imaginary (negative) frequencies are an error."""
    if any(f < 0 for f in freqs_cm):
        raise ValueError(f'imaginary H frequency in {freqs_cm}')
    return 0.5 * CM_EV * sum(freqs_cm)


S_H2_J_MOL_K = 130.680   # S(H2, gas, 298.15 K, 1 bar): CODATA Key Values (Cox, Wagman, Medvedev 1989)
T_K = 298.15
FARADAY = 96485.33212    # J/(V mol): converts J/mol to eV per particle


def minus_t_delta_s(s_h2=S_H2_J_MOL_K, t=T_K):
    """-T Delta S of H(ads) <- 1/2 H2(g), neglecting the entropy of adsorbed H: +1/2 T S(H2) (eV)."""
    return 0.5 * t * s_h2 / FARADAY


def delta_g_h(de_h, dzpe, tds):
    """Delta G_H = Delta E_H + Delta E_ZPE - T Delta S (eV)."""
    return de_h + dzpe - tds


def jobs(folder):
    """All jobs under a folder: Quloud ZIPs (any name) and unpacked output directories."""
    folder = Path(folder)
    for path in sorted(folder.rglob('*.zip')):
        with ZipFile(path) as z:
            for entry in z.namelist():
                marker = PurePosixPath(entry)
                if marker.name == 'QuloudJob.scf.in':
                    try:
                        job = read_job(lambda n: z.read(str(marker.parent / n)), f'{path}/{marker.parent}')
                    except (ValueError, AttributeError, IndexError, TypeError, struct.error) as err:
                        raise ValueError(f'{path}/{entry}: {err}') from err
                    if job:
                        yield job
    for marker in sorted(folder.rglob('QuloudJob.scf.in')):
        if (marker.parent / 'QuloudJob.scf.out').exists():
            job = read_job(lambda n: (marker.parent / n).read_bytes(), str(marker.parent))
            if job:
                yield job


def classify_site(job):
    """Adsorption site of the single H on a (111) slab, from the relaxed structure:
    top (above a 1st-layer atom), fcc (above a 3rd-layer atom), hcp (above a 2nd-layer atom), else bridge."""
    xyz = job.frac @ job.cell
    is_h = np.array([s == 'H' for s in job.species])
    if is_h.sum() != 1:
        raise ValueError(f'{job.source}: expected one H')
    h = xyz[is_h][0]
    metal = xyz[~is_h]
    zs = sorted(set(np.round(metal[:, 2], 1)), reverse=True)
    layers = []
    for z in zs:  # merge z values within 0.5 A into one layer, top first
        if not layers or layers[-1] - z > 0.5:
            layers.append(z)
    shifts = [i * job.cell[0] + j * job.cell[1] for i in (-1, 0, 1) for j in (-1, 0, 1)]

    def lateral(layer):
        atoms = metal[np.abs(metal[:, 2] - layers[layer]) < 0.5]
        return min(np.linalg.norm((a + s - h)[:2]) for a in atoms for s in shifts)

    if lateral(0) < SITE_TOL_A:
        return 'top'
    if len(layers) > 2 and lateral(2) < SITE_TOL_A:
        return 'fcc'
    if lateral(1) < SITE_TOL_A:
        return 'hcp'
    return 'bridge'


def delta_e_h(e_slab_h, e_slab, e_h2):
    """Hydrogen adsorption energy referenced to 1/2 H2: E(slab+H) - E(slab) - E(H2)/2 (eV)."""
    return e_slab_h - e_slab - 0.5 * e_h2


def her_table(all_jobs, xc='PBE'):
    """One row per slab with one H: metal, relaxed site, Delta E_H (eV). Only jobs of the functional xc; a slab with H
    is paired with the clean slab of the same metal and the same spin treatment (spin_polarized in the row)."""
    all_jobs = [j for j in all_jobs if j.phonon is None and j.xc == xc]
    h2 = [j for j in all_jobs if j.kind == 'h2']
    if len(h2) != 1:
        raise ValueError(f'expected one H2 job, found {len(h2)}')
    clean = {}
    for j in all_jobs:
        if j.kind == 'slab' and j.n_h == 0:
            key = (j.metal, j.spin_polarized)
            if key in clean:
                raise ValueError(f'two clean slabs of {j.metal}: {clean[key].source}, {j.source}')
            clean[key] = j
    rows = []
    for j in all_jobs:
        if j.kind == 'slab' and j.n_h == 1:
            rows.append({'metal': j.metal, 'site': classify_site(j), 'spin_polarized': j.spin_polarized,
                         'delta_e_h_eV': delta_e_h(j.energy_eV, clean[(j.metal, j.spin_polarized)].energy_eV,
                                                   h2[0].energy_eV),
                         'source': j.source})
    return rows


def displaces_h_only(job):
    """True for a phonon run that displaced only H (ph.x nat_todo): its metal-metal force constants are all zero."""
    metal = [i for i, s in enumerate(job.species) if s != 'H']
    return not np.any(job.phonon.fc[np.ix_(metal, metal)])


def her_free_energy_table(all_jobs, xc='PBE'):
    """One row per phonon run of a slab with one H: Delta E_H from the relaxations, ZPE from the phonon run,
    and Delta G_H = Delta E_H + Delta E_ZPE - T Delta S. 'displaced' is 'H' (metal held fixed) or 'all'."""
    all_jobs = [j for j in all_jobs if j.xc == xc]
    de = {(r['metal'], r['site']): r['delta_e_h_eV'] for r in her_table(all_jobs, xc)}
    h2 = [j for j in all_jobs if j.kind == 'h2' and j.phonon is not None]
    if len(h2) != 1:
        raise ValueError(f'expected one H2 phonon run, found {len(h2)}')
    half_zpe_h2 = zpe_eV(h_modes(h2[0])) / 2
    mtds = minus_t_delta_s()
    rows = []
    for j in all_jobs:
        if j.kind == 'slab' and j.n_h == 1 and j.phonon is not None:
            site = classify_site(j)
            modes = h_modes(j)
            dzpe = zpe_eV(modes) - half_zpe_h2
            e = de[(j.metal, site)]
            h_only = displaces_h_only(j)
            coupled = '' if h_only else zpe_eV(coupled_h_modes(j)) - half_zpe_h2   # metal free to move as well
            rows.append({'metal': j.metal, 'site': site, 'displaced': 'H' if h_only else 'all',
                         'h_modes_cm': modes, 'delta_e_h_eV': e, 'delta_zpe_eV': dzpe, 'delta_zpe_coupled_eV': coupled,
                         'minus_t_delta_s_eV': mtds, 'delta_g_h_eV': delta_g_h(e, dzpe, -mtds),
                         'source': j.source})
    return rows


# Site colours: the first three slots of the validated default categorical palette (dataviz skill), with a
# marker shape as a second cue. Shared by every figure of the series that distinguishes sites.
SITE_STYLE = {'fcc': ('#257de0', 'o'), 'hcp': ('#f47230', 's'), 'top': ('#00b894', '^')}


def site_plot(rows, path):
    """Delta E_H of every site, metals ordered from the strongest to the weakest binding (most stable site)."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    by_metal = {}
    for r in rows:
        by_metal.setdefault(r['metal'], {})[r['site']] = r['delta_e_h_eV']
    metals = sorted(by_metal, key=lambda m: min(by_metal[m].values()))
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.axhline(0, color='0.55', lw=1, zorder=0)
    for k, (site, (color, marker)) in enumerate(SITE_STYLE.items()):
        xs = [i + (k - 1) * 0.2 for i, m in enumerate(metals) if site in by_metal[m]]
        ys = [by_metal[m][site] for m in metals if site in by_metal[m]]
        ax.plot(xs, ys, ls='', marker=marker, ms=8, color=color, mec='white', mew=1.2)
    ax.set_xticks(range(len(metals)), [f'{m}(111)' for m in metals])
    ax.set_xlim(-0.6, len(metals) - 0.4)
    ax.set_ylabel(r'$\Delta E_\mathrm{H}$ (eV)')
    ax.grid(axis='y', color='0.9', lw=0.8)
    ax.set_axisbelow(True)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    ax.legend(handles=[Line2D([], [], ls='', marker=mk, ms=8, color=c, mec='white', mew=1.2, label=s)
                       for s, (c, mk) in SITE_STYLE.items()],
              loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=190, bbox_inches='tight')
    plt.close(fig)
    return metals


# fcc lattice constants (Angstrom) from Hao et al., Phys. Rev. B 85, 014111 (2012), Table III (checked in the
# accepted manuscript published by APS). 'expt': experiment (Haas, Tran, Blaha, PRB 79, 085104 (2009)) corrected
# for the zero-point anharmonic expansion with QE/PBE phonons; 'pbe_all_electron': PBE with the BAND code.
LATTICE_REF = {
    'Pt': (3.913, 3.971), 'Pd': (3.876, 3.932), 'Ni': (3.509, 3.517), 'Rh': (3.793, 3.827),
    'Ir': (3.832, 3.872), 'Cu': (3.595, 3.630), 'Au': (4.061, 4.147), 'Ag': (4.063, 4.150),
}


def lattice_table(all_jobs, xc='PBE'):
    """One row per bulk vc-relax: computed a, the corrected experiment and the all-electron PBE value."""
    rows = []
    for j in all_jobs:
        if j.kind == 'bulk' and j.xc == xc:
            expt, ae = LATTICE_REF[j.metal]
            rows.append({'metal': j.metal, 'a_A': j.a_fcc, 'a_expt_A': expt, 'rel_err_pct': 100 * (j.a_fcc / expt - 1),
                         'a_pbe_all_electron_A': ae, 'source': j.source})
    return rows


# Norskov et al., J. Electrochem. Soc. 152, J23 (2005), Table I, for the eight metals of this article.
# NORSKOV_DE_H: RPBE, H at fcc on a 2x2 fcc(111) 3-layer slab, coverage 1/4 (eV); their Delta G_H = Delta E_H + 0.24 eV.
# EXCHANGE_CURRENTS: (metal, measured log10(i0 / A cm^-2), single crystal (111)?, reference number in their Table I).
# References: 1 Trasatti 1972; 7 Perez et al. 1998; 8 Pandelov et al., unpublished; 9 Bockris and Reddy 1970;
# 10 Eberhardt et al. 1999; 11 Savadogo and Piron 1990; 12 Markovic and Ross 1999.
NORSKOV_DE_H = {'Au': 0.21, 'Ag': 0.27, 'Pd': -0.38, 'Pt': -0.33, 'Rh': -0.34, 'Ir': -0.21, 'Ni': -0.51, 'Cu': -0.05}
NORSKOV_CORRECTION_EV = 0.24
EXCHANGE_CURRENTS = [
    ('Au', -6.6, True, 7), ('Au', -6.8, True, 8), ('Au', -5.4, False, 9),
    ('Ag', -5.0, True, 10), ('Ag', -7.85, False, 1),
    ('Pd', -3.0, False, 9), ('Pd', -3.0, False, 11),
    ('Pt', -3.1, False, 9), ('Pt', -2.63, False, 1), ('Pt', -3.34, True, 12),
    ('Rh', -3.6, False, 9), ('Rh', -3.22, False, 1),
    ('Ir', -3.7, False, 9), ('Ir', -3.46, False, 1),
    ('Ni', -5.2, False, 9), ('Ni', -5.21, False, 1),
    ('Cu', -5.37, False, 1),
]
VOLCANO_COLOR = '#257de0'   # one series per panel: slot 1 of the validated default palette
# Side of the metal label. Pd and Rh share x with Pt or each other, and Au sits next to Ag, so they go left.
# Tuned on the rendered figure.
LABEL_LEFT = {'Pd', 'Rh', 'Au'}


def _interleaved(metal, dg):
    """True if another metal sits at nearly the same Delta G_H (within 0.03 eV) with measurements between this
    metal's: a line joining this metal's points would then pass the other metal's points."""
    ys = [y for m, y, _, _ in EXCHANGE_CURRENTS if m == metal]
    for other, x in dg.items():
        if other == metal or abs(x - dg[metal]) >= 0.03:
            continue
        oys = [y for m, y, _, _ in EXCHANGE_CURRENTS if m == other]
        if max(min(ys), min(oys)) < min(max(ys), max(oys)):
            return True
    return False


def functional_table(all_jobs):
    """PBE against RPBE for every metal computed with RPBE (clean slab and H at fcc): lattice constant and
    Delta E_H at fcc, with Norskov et al.'s RPBE value (their slab: 3 layers, top layer relaxed, no spin).
    The RPBE value uses the same spin treatment as the PBE run of that metal (Ni spin-polarised); a run with the
    other treatment (Ni without spin, as Norskov et al.) goes to delta_e_h_rpbe_nospin_eV ('' if absent)."""
    all_jobs = list(all_jobs)
    lat = {xc: {r['metal']: r['a_A'] for r in lattice_table(all_jobs, xc)} for xc in ('PBE', 'RPBE')}
    de = {xc: {(r['metal'], r['spin_polarized']): r['delta_e_h_eV'] for r in her_table(all_jobs, xc)
               if r['site'] == 'fcc'} for xc in ('PBE', 'RPBE')}
    rows = []
    for (m, spin), v in sorted(de['PBE'].items()):
        if (m, spin) in de['RPBE']:
            nospin = de['RPBE'].get((m, False), '') if spin else ''
            rows.append({'metal': m, 'a_pbe_A': lat['PBE'][m], 'a_rpbe_A': lat['RPBE'][m],
                         'delta_e_h_pbe_eV': v, 'delta_e_h_rpbe_eV': de['RPBE'][(m, spin)],
                         'delta_e_h_rpbe_nospin_eV': nospin, 'delta_e_h_norskov_eV': NORSKOV_DE_H[m]})
    return rows


def volcano_plot(panels, path):
    """Measured exchange currents against Delta G_H, one panel per (title, {metal: Delta G_H in eV}), sharing the
    y axis. Filled: polycrystalline; open: single crystal (111). The 0 line is thermoneutral adsorption.
    Measurements of one metal are joined by a vertical line and named once, beside the middle of the line; where
    another metal's measurements fall between them at nearly the same x (_interleaved), each point is named."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.patheffects as pe
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 4.4), sharey=True, squeeze=False)
    for ax, (title, dg) in zip(axes[0], panels):
        ax.axvline(0, color='0.6', lw=1, zorder=0)
        for metal, x in dg.items():
            pts = [(y, sc) for m, y, sc, _ in EXCHANGE_CURRENTS if m == metal]
            for y, sc in pts:
                ax.plot(x, y, 'o', ms=8, mec=VOLCANO_COLOR, mew=2, mfc='white' if sc else VOLCANO_COLOR, zorder=3,
                        path_effects=[pe.withStroke(linewidth=4.5, foreground='white')])   # ring between overlaps
            ys = [y for y, _ in pts]
            if _interleaved(metal, dg):
                label_ys = sorted(set(ys))
            else:
                if max(ys) - min(ys) > 0.05:
                    ax.plot([x, x], [min(ys), max(ys)], color=VOLCANO_COLOR, lw=1.2, zorder=2)
                label_ys = [(max(ys) + min(ys)) / 2]
            left = metal in LABEL_LEFT
            for y in label_ys:
                ax.annotate(metal, (x, y), xytext=(-8 if left else 8, 0), textcoords='offset points',
                            ha='right' if left else 'left', va='center', fontsize=10, color='0.15')
        ax.set_title(title, fontsize=10.5, color='0.15')
        ax.set_xlabel(r'$\Delta G_\mathrm{H}$ (eV)')
        ax.grid(axis='y', color='0.9', lw=0.8)
        ax.set_axisbelow(True)
        for s in ('top', 'right'):
            ax.spines[s].set_visible(False)
        ax.set_xlim(-0.65, 0.65)
    axes[0][0].set_ylabel(r'$\log_{10}\,(i_0\ /\ \mathrm{A\,cm^{-2}})$')
    handles = [Line2D([], [], ls='', marker='o', ms=8, mec=VOLCANO_COLOR, mew=2, mfc=VOLCANO_COLOR,
                      label='polycrystalline'),
               Line2D([], [], ls='', marker='o', ms=8, mec=VOLCANO_COLOR, mew=2, mfc='white',
                      label='single crystal (111)')]
    fig.legend(handles=handles, loc='upper center', ncol=2, frameon=False, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, dpi=190)
    plt.close(fig)


def site_map(all_jobs, metal, path):
    """Top view of the (111) slab of one metal with the relaxed H position of each site (fcc, hcp, top).
    Atoms of the outermost three layers are drawn, periodic images included, with the 2x2 cell outlined."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    slabs = {classify_site(j): j for j in all_jobs
             if j.kind == 'slab' and j.metal == metal and j.n_h == 1 and j.phonon is None}
    ref = slabs['fcc']
    cell = ref.cell
    is_m = np.array([s != 'H' for s in ref.species])
    z = ref.frac[is_m, 2]
    layers = sorted(set(np.round(z, 2)), reverse=True)[:3]
    fig, ax = plt.subplots(figsize=(4.6, 4.2))
    shades = [('0.35', 15.0, 'outermost layer'), ('0.65', 12.0, 'second layer'), ('0.85', 9.0, 'third layer')]
    for layer, (gray, size, _) in reversed(list(zip(layers, shades))):
        frac = ref.frac[is_m][np.isclose(np.round(z, 2), layer)]
        for i in range(-1, 3):
            for k in range(-1, 3):
                xy = (frac[:, :2] % 1 + [i, k]) @ cell[:2, :2]
                ax.plot(xy[:, 0], xy[:, 1], ls='', marker='o', ms=size, color=gray, mec='white', mew=0.8)
    corners = np.array([[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]) @ cell[:2, :2]
    ax.plot(corners[:, 0], corners[:, 1], color='0.2', lw=1)
    for site, (color, marker) in SITE_STYLE.items():
        j = slabs[site]
        h = j.frac[[s == 'H' for s in j.species]][0, :2] % 1 @ cell[:2, :2]
        ax.plot(h[0], h[1], ls='', marker=marker, ms=6.5, color=color, mec='white', mew=0.8)   # small: keeps the atom below visible
    pad = 1.2
    ax.set_xlim(corners[:, 0].min() - pad, corners[:, 0].max() + pad)
    ax.set_ylim(corners[:, 1].min() - pad, corners[:, 1].max() + pad)
    ax.set_aspect('equal')
    ax.axis('off')
    handles = [Line2D([], [], ls='', marker=mk, ms=6.5, color=c, mec='white', mew=0.8, label=f'H ({s})')
               for s, (c, mk) in SITE_STYLE.items()]
    handles += [Line2D([], [], ls='', marker='o', ms=s * 0.7, color=g, label=lab) for g, s, lab in shades]
    ax.legend(handles=handles, loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False,
              fontsize=8.5, columnspacing=1.5, handletextpad=0.4)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=190, bbox_inches='tight')
    plt.close(fig)


def write_csv(rows, path, keys):
    import csv
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(keys)
        for r in rows:
            w.writerow([' '.join(f'{x:.1f}' for x in r[k]) if isinstance(r[k], list)
                        else f'{r[k]:.4f}' if isinstance(r[k], float) else r[k] for k in keys])


def main(folder, out='her_results'):
    """python3 her_analysis.py <folder of downloaded ZIPs or output folders> [output folder]"""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    all_jobs = list(jobs(folder))
    de = sorted(her_table(all_jobs), key=lambda r: (r['metal'], r['delta_e_h_eV']))
    write_csv(de, out / 'delta_e_h.csv', ['metal', 'site', 'delta_e_h_eV', 'source'])
    dg = sorted(her_free_energy_table(all_jobs), key=lambda r: (r['delta_g_h_eV'], r['displaced']))
    write_csv(dg, out / 'delta_g_h.csv', ['metal', 'site', 'displaced', 'h_modes_cm', 'delta_e_h_eV',
                                          'delta_zpe_eV', 'delta_zpe_coupled_eV', 'minus_t_delta_s_eV',
                                          'delta_g_h_eV', 'source'])
    site_plot(de, out / 'delta_e_h_sites.png')
    site_map(all_jobs, 'Pt', out / 'pt111_sites.png')
    lat = sorted(lattice_table(all_jobs), key=lambda r: r['rel_err_pct'])
    write_csv(lat, out / 'lattice_constants.csv', ['metal', 'a_A', 'a_expt_A', 'rel_err_pct', 'a_pbe_all_electron_A',
                                                   'source'])
    best = {r['metal']: r['delta_g_h_eV'] for r in dg if r['displaced'] == 'H'}
    volcano_plot([('Nørskov et al. 2005 (RPBE)', {m: v + NORSKOV_CORRECTION_EV for m, v in NORSKOV_DE_H.items()}),
                  ('this work (PBE)', best)], out / 'volcano.png')
    if any(j.xc == 'RPBE' for j in all_jobs):
        fx = functional_table(all_jobs)
        write_csv(fx, out / 'functional_comparison.csv', ['metal', 'a_pbe_A', 'a_rpbe_A', 'delta_e_h_pbe_eV',
                                                          'delta_e_h_rpbe_eV', 'delta_e_h_rpbe_nospin_eV',
                                                          'delta_e_h_norskov_eV'])
        for r in fx:
            nospin = r['delta_e_h_rpbe_nospin_eV']
            print(f"{r['metal']:2s} fcc  dE_H PBE {r['delta_e_h_pbe_eV']:+.3f}  RPBE {r['delta_e_h_rpbe_eV']:+.3f}"
                  + (f"  RPBE without spin {nospin:+.3f}" if nospin != '' else '')
                  + f"  Norskov et al. {r['delta_e_h_norskov_eV']:+.2f} eV")
    for r in dg:
        print(f"{r['metal']:2s} {r['site']:3s} {r['displaced']:3s}  dE_H {r['delta_e_h_eV']:+.3f}  "
              f"dZPE {r['delta_zpe_eV']:+.3f}  -TdS {r['minus_t_delta_s_eV']:+.3f}  dG_H {r['delta_g_h_eV']:+.3f} eV")
    print(f'written to {out}/')


if __name__ == '__main__':
    import sys
    main(*sys.argv[1:])

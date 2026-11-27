import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.patches import Circle, Rectangle
from scipy import signal

# ======================= Parameters =======================
# --- Continuous system: G(s) = ωn² / (s² + 2ξωn s + ωn²) (ch. 3) ---
# e.g. relocated PI speed loop: ωn = sqrt(ki/J), ξ = (kp + B) / (2 J ωn)
wn = 6.0                # Natural pulse ωn [rad/s]
xi = 0.3                # Damping ξ

# --- Discretization ---
T = 0.05                # Sampling time [s] (static figures)
# Methods to compare. Any of 'forward', 'backward', 'tustin', 'zoh' (exact pole mapping)
methods = ['forward', 'backward', 'tustin']
show_exact = True       # Also mark the exact discrete poles z = e^{sT} in the z-planes
t_end = 3.0             # Simulation time [s]

# --- Integrator test (eqs. 6.15, 6.20, 6.25): integrate u(t) = sin(2π f_u t) ---
f_u = 1.0               # Input frequency [Hz]

# --- Display mode ---
animate = True         # False -> 4 separate static figures | True -> 1 animated window
T_min = 0.01            # Animation: T sweeps from T_min ...
T_max = 0.3             # ... up to T_max [s]
n_frames = 100          # Animation frames
interval = 100          # ms between frames

# --- Output figures ---
save_figs = False        # True -> save figures (static) or a GIF (animation) to save_dir
save_dir = 'figures'    # Output folder
save_format = 'pdf'     # Static figures: 'pdf', 'png', 'svg', ...
# ==========================================================

num = [wn ** 2]
den = [1, 2 * xi * wn, wn ** 2]
p_s = np.roots(den)     # continuous poles

# s -> z pole mappings: each one approximates the exact z = e^{sT}
z_map = {
    'forward':  lambda s, T: 1 + s * T,                          # e^{sT} ≈ 1 + sT
    'backward': lambda s, T: 1 / (1 - s * T),                    # e^{sT} = 1/e^{-sT} ≈ 1/(1 - sT)
    'tustin':   lambda s, T: (1 + s * T / 2) / (1 - s * T / 2),  # e^{sT} = e^{sT/2}/e^{-sT/2}
    'zoh':      lambda s, T: np.exp(s * T),                      # exact
}
scipy_name = {'forward': 'euler', 'backward': 'backward_diff', 'tustin': 'bilinear', 'zoh': 'zoh'}
labels = {'forward': 'Forward (6.12)', 'backward': 'Backward (6.17)',
          'tustin': 'Tustin (6.22)', 'zoh': 'ZOH (exact poles)'}
colors = {'forward': 'tab:red', 'backward': 'tab:blue', 'tustin': 'tab:green', 'zoh': 'tab:purple'}


def discretize(T):
    # Discrete transfer function and stability of every method
    out = {}
    for m in methods:
        numd, dend, _ = signal.cont2discrete((num, den), T, method=scipy_name[m])
        numd = np.atleast_2d(numd)[0]
        numd[np.abs(numd) < 1e-12 * np.abs(numd).max()] = 0   # remove round-off leading terms
        numd = np.trim_zeros(numd, 'f')
        out[m] = (numd, dend, np.max(np.abs(np.roots(dend))) < 1)
    return out


# Summary in the terminal
print(f"Continuous poles: {np.round(p_s, 3)}  (ωn = {wn}, ξ = {xi})")
T_fw = np.min(-2 * p_s.real / np.abs(p_s) ** 2)   # |1 + pT| < 1  <=>  T < -2 Re(p)/|p|²
print(f"Forward Euler stable only for T < {T_fw:.4f} s (= 2ξ/ωn for complex poles)")
print(f"Tustin warps the resonance: ωn = {wn} rad/s appears at "
      f"(2/T)·atan(ωn T/2) = {2 / T * np.arctan(wn * T / 2):.3f} rad/s (T = {T})")
for m, (_, dend, stable) in discretize(T).items():
    print(f"  {labels[m]:18s} z-poles = {np.round(np.roots(dend), 4)}, "
          f"|z| = {np.round(np.abs(np.roots(dend)), 4)} -> {'stable' if stable else 'UNSTABLE'}")

# Figures and axes
cols = 1 + len(methods)
if animate:
    fig = plt.figure(figsize=(3.6 * cols, 9))
    gs = fig.add_gridspec(2, 1)
    top, bottom = gs[0].subgridspec(1, cols), gs[1].subgridspec(1, 3)
    ax_s = fig.add_subplot(top[0])
    ax_z = {m: fig.add_subplot(top[i + 1]) for i, m in enumerate(methods)}
    ax_step, ax_int, ax_freq = (fig.add_subplot(bottom[i]) for i in range(3))
else:
    fig_p, axs = plt.subplots(1, cols, figsize=(3.8 * cols, 4.2))
    ax_s, ax_z = axs[0], {m: axs[i + 1] for i, m in enumerate(methods)}
    fig_st, ax_step = plt.subplots(figsize=(8, 4.5))
    fig_i, ax_int = plt.subplots(figsize=(8, 4.5))
    fig_f, ax_freq = plt.subplots(figsize=(8, 4.5))
    figs = {'poles': fig_p, 'step': fig_st, 'integrator': fig_i, 'frequency': fig_f}
all_axes = [ax_s, *ax_z.values(), ax_step, ax_int, ax_freq]

# Fixed axis limits (same over the whole sweep)
T_all = np.linspace(T_min, T_max, n_frames) if animate else [T]
z_lim = min(5.0, max(1.5, 1.1 * max(np.abs(z_map[m](p_s, Tk)).max()
                                     for m in methods for Tk in T_all)))
s_lim = 1.5 * np.abs(p_s).max()
t_c = np.linspace(0, t_end, 1000)
_, y_c = signal.step((num, den), T=t_c)


def draw(T):
    for ax in all_axes:
        ax.cla()
    d = discretize(T)

    # --- s-plane: poles and stability regions of forward/backward ---
    ax_s.add_patch(Rectangle((-s_lim, -s_lim), s_lim, 2 * s_lim, color='gray', alpha=0.15,
                             label="Stable (Re s < 0)"))
    if 'forward' in methods:   # forward stable  <=>  s inside circle centre -1/T, radius 1/T
        ax_s.add_patch(Circle((-1 / T, 0), 1 / T, fill=False, ls='--', color=colors['forward'],
                              label="Forward: stable inside"))
    if 'backward' in methods:  # backward stable <=>  s outside circle centre +1/T, radius 1/T
        ax_s.add_patch(Circle((1 / T, 0), 1 / T, fill=False, ls=':', color=colors['backward'],
                              label="Backward: stable outside"))
    ax_s.plot(p_s.real, p_s.imag, 'kx', ms=10, mew=2, label="Poles")
    ax_s.set_title(f"s-plane (ωn={wn}, ξ={xi}, T={T:.3f} s)")
    ax_s.set_xlim(-s_lim, s_lim)
    ax_s.set_ylim(-s_lim, s_lim)
    ax_s.set_xlabel("Re s")
    ax_s.set_ylabel("Im s")

    # --- z-planes: image of the stable s half-plane (as in Fig. 6.3) and mapped poles ---
    for m, ax in ax_z.items():
        c = colors[m]
        if m == 'forward':
            region = Rectangle((-z_lim, -z_lim), 1 + z_lim, 2 * z_lim, color=c, alpha=0.12)
        elif m == 'backward':
            region = Circle((0.5, 0), 0.5, color=c, alpha=0.15)
        else:
            region = Circle((0, 0), 1, color=c, alpha=0.15)
        ax.add_patch(region)
        ax.add_patch(Circle((0, 0), 1, fill=False, color='k', lw=1))   # stability limit
        zp = z_map[m](p_s, T)
        ax.plot(zp.real, zp.imag, 'x', color=c, ms=10, mew=2, label="Mapped poles")
        if show_exact and m != 'zoh':
            ze = np.exp(p_s * T)
            ax.plot(ze.real, ze.imag, 'o', mfc='none', color='k', label="Exact e^{sT}")
        stable = d[m][2]
        ax.set_title(f"{labels[m]}: {'stable' if stable else 'UNSTABLE'}",
                     color='k' if stable else 'red')
        ax.set_xlim(-z_lim, z_lim)
        ax.set_ylim(-z_lim, z_lim)
        ax.set_xlabel("Re z")
    for ax in [ax_s, *ax_z.values()]:
        ax.set_aspect('equal')
        ax.axhline(0, color='k', lw=0.5)
        ax.axvline(0, color='k', lw=0.5)

    # --- Step response: continuous vs discretized ---
    ax_step.plot(t_c, y_c, 'k', lw=1.5, label="Continuous")
    n = int(round(t_end / T)) + 1
    for m, (numd, dend, stable) in d.items():
        _, y = signal.dlsim((numd, dend, T), np.ones(n))
        ax_step.step(np.arange(n) * T, np.squeeze(y), where='post', color=colors[m],
                     label=labels[m] + ("" if stable else " - UNSTABLE"))
    ax_step.set_xlim(0, t_end)
    ax_step.set_ylim(min(0, y_c.min()) - 0.3, 1.8 * y_c.max())
    ax_step.set_title(f"Step response, T = {T:.3f} s")
    ax_step.set_xlabel("Time [s]")
    ax_step.set_ylabel("y")

    # --- Integrator 1/s on a sine: the three update rules ---
    w_u = 2 * np.pi * f_u
    tk = np.arange(0, t_end + T / 2, T)
    u = np.sin(w_u * tk)
    rules = {
        'forward':  np.concatenate([[0], np.cumsum(T * u[:-1])]),                  # (6.16)
        'backward': np.concatenate([[0], np.cumsum(T * u[1:])]),                   # (6.21)
        'tustin':   np.concatenate([[0], np.cumsum(T * (u[1:] + u[:-1]) / 2)]),    # trapezoid
    }
    ax_int.plot(t_c, (1 - np.cos(w_u * t_c)) / w_u, 'k', lw=1.5, label="Exact ∫u dt")
    for m in methods:
        if m in rules:   # (ZOH of 1/s is identical to forward)
            ax_int.plot(tk, rules[m], '.-', color=colors[m], label=labels[m])
    ax_int.set_xlim(0, t_end)
    ax_int.set_title(f"Integrator applied to sin(2π·{f_u:g}·t), T = {T:.3f} s")
    ax_int.set_xlabel("Time [s]")
    ax_int.set_ylabel("∫u dt")

    # --- Frequency response up to Nyquist (Tustin warping) ---
    w_nyq = np.pi / T
    w = np.logspace(np.log10(wn / 20), np.log10(w_nyq), 600)
    _, Hc = signal.freqresp((num, den), w)
    ax_freq.semilogx(w, 20 * np.log10(np.abs(Hc)), 'k', lw=1.5, label="Continuous")
    for m, (numd, dend, stable) in d.items():
        _, Hd = signal.dfreqresp(signal.dlti(numd, dend, dt=T), w * T)   # w in rad/sample
        ax_freq.semilogx(w, 20 * np.log10(np.abs(Hd)), color=colors[m],
                         ls='-' if stable else ':', label=labels[m])
    ax_freq.axvline(wn, color='gray', ls='--', lw=1, label="ωn")
    ax_freq.axvline(w_nyq, color='k', ls=':', lw=1, label="Nyquist π/T")
    ax_freq.set_title(f"Magnitude, T = {T:.3f} s")
    ax_freq.set_xlabel("ω [rad/s]")
    ax_freq.set_ylabel("|G| [dB]")
    ax_freq.set_ylim(-40, 25)

    for ax in all_axes:
        ax.grid(True)
        ax.legend(fontsize=7, loc='upper right')


if save_figs:
    os.makedirs(save_dir, exist_ok=True)

if animate:
    # T sweeps from T_min up to T_max
    draw(T_all[0])
    fig.tight_layout()
    ani = animation.FuncAnimation(fig, lambda i: draw(T_all[i]), frames=n_frames,
                                  interval=interval)
    if save_figs:
        path = os.path.join(save_dir, f"discretization_sweep_T{T_min:g}-{T_max:g}.gif")
        print(f"Saving {path} (may take a while)...")
        ani.save(path, writer='pillow', fps=1000 / interval)
else:
    draw(T)
    # Layout and (optional) saving: e.g. figures/discretization_poles_T0.05.pdf
    for name, fig in figs.items():
        fig.tight_layout()
        if save_figs:
            path = os.path.join(save_dir, f"discretization_{name}_T{T:g}.{save_format}")
            fig.savefig(path, bbox_inches='tight')
            print(f"Saved {path}")

plt.show()

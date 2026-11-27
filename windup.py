import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from scipy.integrate import solve_ivp

# ======================= Parameters =======================
# --- Motor: J dω/dt = sat(τ) - B ω  (notes: friction neglected -> B = 0) ---
J = 1.0             # Inertia [kg m^2]
B = 0.0             # Viscous friction [N m s/rad]

# --- PI controller ---
kp = 2.0            # Proportional gain
ki = 4.0            # Integral gain

# --- Actuator saturation (7.1) ---
tau_max = 0.5       # Torque limit ±tau_max [N m]

# --- Anti-windup (Fig. 7.2): the integrator receives e - k_aw (τ - sat(τ)) ---
k_aw_list = [0.2, 2.0]   # One anti-windup simulation per gain

# Cases to show. Any of 'no_saturation', 'saturation', 'anti_windup'
selection = ['no_saturation', 'saturation', 'anti_windup']

# --- Reference: step of amplitude w_ref at t_step ---
w_ref = 1.0         # Step amplitude [rad/s]
t_step = 1.0        # Step time [s]
t_end = 10.0        # Simulation time [s]

# --- Display mode ---
animate = True      # True -> animation in one window | False -> separate static figures
n_frames = 200      # Animation frames
interval = 30       # ms between frames

# --- Output figures ---
save_figs = False   # True -> save figures (static) or a GIF (animation) to save_dir
save_dir = 'figures'
save_format = 'pdf' # Static figures: 'pdf', 'png', 'svg', ...
# ==========================================================

t = np.linspace(0, t_end, 3000)

# Cases: (label, saturation on, anti-windup gain); 'anti_windup' -> one case per gain
cases = []
if 'no_saturation' in selection:
    cases.append(("No saturation", False, 0.0))
if 'saturation' in selection:
    cases.append(("Saturation (windup)", True, 0.0))
if 'anti_windup' in selection:
    cases += [(f"Anti-windup, k_aw = {k:g}", True, k) for k in k_aw_list]


def ref(t):
    # Step reference applied at t_step
    return w_ref * (t >= t_step)


def sat(tau):
    # Saturation (7.1)
    return np.clip(tau, -tau_max, tau_max)


def controller(t, w, xi, saturated):
    # PI output τ (before saturation) and torque actually applied to the motor
    tau = kp * (ref(t) - w) + ki * xi
    return tau, sat(tau) if saturated else tau


def dynamics(t, x, saturated, k_aw):
    # States: x = [ω, ξ], ξ = integrator state (integral term = ki ξ)
    w, xi = x
    tau, tau_applied = controller(t, w, xi, saturated)
    dw = (tau_applied - B * w) / J
    dxi = (ref(t) - w) - k_aw * (tau - tau_applied)   # anti-windup feedback
    return [dw, dxi]


# Simulate every case
results = []   # (label, ω, integral term, τ requested, τ applied)
for label, saturated, k_aw in cases:
    sol = solve_ivp(dynamics, (0, t_end), [0.0, 0.0], t_eval=t, args=(saturated, k_aw),
                    max_step=t[1] - t[0])
    w, xi = sol.y
    tau, tau_applied = controller(t, w, xi, saturated)
    results.append((label, w, ki * xi, tau, tau_applied))

# Overshoot and 2% settling time
print(f"Step {w_ref} rad/s at t = {t_step} s, saturation ±{tau_max} N m "
      f"(unsaturated PI asks kp·w_ref = {kp * w_ref:g} N m at the step)")
for label, w, *_ in results:
    overshoot = 100 * (w.max() - w_ref) / w_ref
    outside = np.where(np.abs(w - w_ref) > 0.02 * abs(w_ref))[0]
    t_s = t[outside[-1]] - t_step if len(outside) and outside[-1] < len(t) - 1 else np.nan
    print(f"  {label:26s} overshoot = {overshoot:6.1f} %, settling time (2%) = {t_s:.2f} s")

# Figures and axes: speed, integral term, torque
names = ('speed', 'integral', 'torque')
if animate:
    fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True,
                             gridspec_kw={'height_ratios': [2, 1, 1]})
    ax = dict(zip(names, axes))
else:
    figs = {n: plt.subplots(figsize=(8, 4.5)) for n in names}
    ax = {n: a for n, (_, a) in figs.items()}

ax['speed'].plot(t, ref(t), 'k--', lw=1.5, label="Reference")
ax['torque'].axhline(tau_max, color='gray', ls=':', lw=1, label="±τ_max")
ax['torque'].axhline(-tau_max, color='gray', ls=':', lw=1)
ax['integral'].axhline(0, color='k', lw=0.8)

lines = []   # (speed, integral, τ requested, τ applied) lines per case
for label, *_ in results:
    l_w, = ax['speed'].plot([], [], label=label)
    c = l_w.get_color()
    l_i, = ax['integral'].plot([], [], color=c, label=label)
    l_tr, = ax['torque'].plot([], [], color=c, ls='--', lw=1)   # requested τ
    l_ta, = ax['torque'].plot([], [], color=c, label=label)     # applied sat(τ)
    lines.append((l_w, l_i, l_tr, l_ta))
ax['torque'].plot([], [], 'k--', lw=1, label="requested τ")
ax['torque'].plot([], [], 'k-', label="applied sat(τ)")


def limits(a, arrays, clip=None):
    # Fixed y-limits (lines start empty in the animation); optional clipping
    lo, hi = min(x.min() for x in arrays), max(x.max() for x in arrays)
    if clip:
        lo, hi = max(lo, -clip), min(hi, clip)
    pad = 0.1 * (hi - lo + 1e-9)
    a.set_ylim(lo - pad, hi + pad)


limits(ax['speed'], [r[1] for r in results] + [ref(t)])
limits(ax['integral'], [r[2] for r in results])
limits(ax['torque'], [r[3] for r in results] + [r[4] for r in results], clip=4 * tau_max)

titles = {'speed': f"Speed: PI with saturation ±{tau_max} N m (kp={kp}, ki={ki})",
          'integral': "Integral term k_i ∫(e − k_aw(τ − sat τ)) dt",
          'torque': "Motor torque: requested (dashed) vs applied (solid)"}
ylabels = {'speed': "Speed [rad/s]", 'integral': "Integral term [N m]", 'torque': "Torque [N m]"}
for n, a in ax.items():
    a.set_xlim(0, t_end)
    a.set_title(titles[n])
    a.set_ylabel(ylabels[n])
    a.set_xlabel("Time [s]")
    a.grid(True)
    a.legend(fontsize=8, loc='upper right')


def update(k):
    # Draw every curve up to sample k
    for (l_w, l_i, l_tr, l_ta), (_, w, integ, tau, tau_a) in zip(lines, results):
        l_w.set_data(t[:k], w[:k])
        l_i.set_data(t[:k], integ[:k])
        l_tr.set_data(t[:k], tau[:k])
        l_ta.set_data(t[:k], tau_a[:k])
    return [l for group in lines for l in group]


if save_figs:
    os.makedirs(save_dir, exist_ok=True)

if animate:
    idx = np.linspace(1, len(t), n_frames).astype(int)   # frames -> simulation samples
    fig.tight_layout()
    ani = animation.FuncAnimation(fig, lambda i: update(idx[i]), frames=n_frames,
                                  interval=interval, blit=True)
    if save_figs:
        path = os.path.join(save_dir, f"windup_taumax{tau_max:g}.gif")
        print(f"Saving {path} (may take a while)...")
        ani.save(path, writer='pillow', fps=1000 / interval)
else:
    update(len(t))
    # Layout and (optional) saving: e.g. figures/windup_speed_taumax0.5.pdf
    for name, (f, _) in figs.items():
        f.tight_layout()
        if save_figs:
            path = os.path.join(save_dir, f"windup_{name}_taumax{tau_max:g}.{save_format}")
            f.savefig(path, bbox_inches='tight')
            print(f"Saved {path}")

plt.show()
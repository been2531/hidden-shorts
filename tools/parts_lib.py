"""Python helpers for the reusable Hidden Systems parts library.

Geometry types understood by assembly.js / shotlib/lib/parts.js:

  cell / 18650 / 21700  — PVC-wrapped li-ion cylinder (engine)
  cell_holder           — black socket plates + nickel strips (engine)
  pcb                   — FR4 board with chips, traces, weld pads
  lens                  — glass element with a metal ring
  usbc / usb_c          — USB-C shell, tongue and pins
  logo_plate            — blank metal plate (no brand lettering)
"""

def cell(r=0.9, h=6.5, color=(0.07, 0.22, 0.42), seg=48):
    return {"type": "cell", "r": r, "h": h, "seg": seg}, list(color)


def cell_holder(size=(7.55, 6.35, 22.4), color=(0.035, 0.036, 0.038)):
    return {"type": "cell_holder", "size": list(size)}, list(color)


def pcb(size=(6.6, 5.2, 0.40), color=(0.055, 0.145, 0.085)):
    return {"type": "pcb", "size": list(size)}, list(color)


def lens(r=1.1, h=0.55, color=(0.72, 0.86, 0.92)):
    return {"type": "lens", "r": r, "h": h}, list(color)


def usb_c(w=1.15, h=0.42, d=0.85, color=(0.62, 0.63, 0.65)):
    return {"type": "usbc", "w": w, "h": h, "d": d}, list(color)


def logo_plate(size=(3.2, 1.1, 0.08), color=(0.78, 0.78, 0.80)):
    return {"type": "logo_plate", "size": list(size)}, list(color)


TYPES = ("cell", "18650", "21700", "cell_holder", "pcb", "lens", "usbc", "usb_c", "logo_plate")

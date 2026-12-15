"""Interactive helpers for the hands-on notebooks.

`interact(fn, a=Int(...), b=Choice(...))` shows sliders when ipywidgets is available in a live
Jupyter session and otherwise calls `fn` once with the default values, so every notebook also runs
headless (setup/run_all.sh) and in editors without widget support.

`check(...)` gives immediate feedback on the "Your turn" exercises; an unanswered exercise
(left as None) is reported, never treated as an error.
"""
import math
from . import HEADLESS

try:
    from IPython.display import display, Markdown, HTML
    HAVE_IPYTHON = True
except ImportError:                                   # plain Python (dry runs): print instead
    HAVE_IPYTHON = False

    def display(*objs):
        for o in objs:
            print(getattr(o, "data", o))

    class Markdown:
        def __init__(self, data):
            self.data = data

    HTML = Markdown

try:
    import ipywidgets as W
    HAVE_WIDGETS = HAVE_IPYTHON and not HEADLESS
except ImportError:
    W = None
    HAVE_WIDGETS = False


# ----------------------------------------------------------------------------- controls
class _Control:
    def __init__(self, value, description=None):
        self.value, self.description = value, description


class Int(_Control):
    def __init__(self, value, min, max, step=1, description=None):
        super().__init__(value, description)
        self.min, self.max, self.step = min, max, step

    def widget(self, name):
        return W.IntSlider(value=self.value, min=self.min, max=self.max, step=self.step,
                           description=self.description or name, continuous_update=False,
                           style={"description_width": "initial"}, layout=W.Layout(width="360px"))


class Float(_Control):
    def __init__(self, value, min, max, step=0.01, description=None):
        super().__init__(value, description)
        self.min, self.max, self.step = min, max, step

    def widget(self, name):
        return W.FloatSlider(value=self.value, min=self.min, max=self.max, step=self.step,
                             description=self.description or name, continuous_update=False,
                             style={"description_width": "initial"}, layout=W.Layout(width="360px"))


class Choice(_Control):
    def __init__(self, options, value=None, description=None):
        super().__init__(options[0] if value is None else value, description)
        self.options = list(options)

    def widget(self, name):
        return W.Dropdown(options=self.options, value=self.value, description=self.description or name,
                          style={"description_width": "initial"})


class Toggle(_Control):
    def widget(self, name):
        return W.Checkbox(value=bool(self.value), description=self.description or name, indent=False)


class Text(_Control):
    def widget(self, name):
        return W.Text(value=str(self.value), description=self.description or name,
                      style={"description_width": "initial"})


def interact(fn, **controls):
    """Call fn(**values) on every change of the controls; without widgets, once with the defaults."""
    if not HAVE_WIDGETS:
        print("(static view: defaults shown; in Jupyter with ipywidgets these become sliders)")
        return fn(**{k: c.value for k, c in controls.items()})
    widgets = {k: c.widget(k) for k, c in controls.items()}
    out = W.interactive_output(fn, widgets)
    rows = list(widgets.values())
    box = W.VBox([W.HBox(rows[i:i + 2]) for i in range(0, len(rows), 2)])
    display(box, out)
    return None


# ----------------------------------------------------------------------------- exercises
def _close(a, b, tol):
    try:
        if isinstance(b, (list, tuple)):
            return len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
        if isinstance(b, float) or tol:
            return math.isclose(float(a), float(b), rel_tol=tol or 1e-9, abs_tol=tol or 1e-12)
        return a == b
    except (TypeError, ValueError):
        return False


def check(label, answer, expected, tol=None, hint=None):
    """Print feedback for a 'Your turn' answer. None or ... means not attempted yet."""
    if answer is None or answer is Ellipsis:
        print(f"[ ] {label}: not answered yet." + (f"  Hint: {hint}" if hint else ""))
        return None
    ok = _close(answer, expected, tol)
    if ok:
        print(f"[✔] {label}: correct.")
    else:
        print(f"[✘] {label}: not yet (got {answer!r})." + (f"  Hint: {hint}" if hint else ""))
    return ok


def note(text):
    """A highlighted remark in the output area (Markdown in Jupyter, plain text elsewhere)."""
    display(Markdown(text))

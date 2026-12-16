"""Source-matched assessment recipes with independently computed answers."""
from fractions import Fraction
import random
from typing import NamedTuple


class Topic(NamedTuple):
    name: str
    objective: str
    anchor: str


TOPICS = {
    "circuit": Topic("Electric current and circuits", "Explain when a circuit carries current.",
                     "continuous and closed path of an electric current"),
    "voltage": Topic("Potential difference", "Relate work, charge, and potential difference.",
                      "work done to move a unit charge"),
    "ohm": Topic("Ohm’s law", "Calculate voltage, current, or resistance using Ohm’s law.",
                  "V/I is a constant ratio"),
    "resistivity": Topic("Resistivity", "Identify how material affects resistance.",
                         "called the electrical resistivity"),
    "series": Topic("Resistors in series", "Find series resistance and circuit current.",
                     "it is equal to the sum of the two resistances"),
    "parallel": Topic("Resistors in parallel", "Find equivalent resistance and branch current.",
                       "equivalent resistance of the parallel combination"),
    "wire": Topic("Cutting and reconnecting a wire", "Relate wire length to resistance and calculate the resistance of reconnected pieces.",
                  "wire of resistance R is cut into five equal parts"),
    "heat": Topic("Heating effect of current", "Apply Joule’s law to resistive heating.",
                   "directly proportional to the square of current"),
    "power": Topic("Electric power", "Find electrical power and energy use.",
                    "rate at which electric energy is dissipated"),
}


def matching_topics(passages):
    for identifier, topic in TOPICS.items():
        for passage in passages:
            if topic.anchor.casefold() in passage.text.casefold():
                yield identifier, topic, passage.page
                break


def render(value):
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else str(value)


def calculation(identifier, difficulty, variant):
    a, b = 3 + variant % 4, 2 + variant % 3
    if identifier == "ohm":
        if difficulty == "Foundational":
            return f"A resistor has {a*b} V across it and carries {b} A. Use R = V/I.", "resistance", a, "Ω", f"R = {a*b}/{b} = {a} Ω."
        if difficulty == "Application":
            return f"A resistor carries {b} A at {a*b} V. Its temperature stays constant and the voltage doubles.", "new current", 2*b, "A", f"At constant resistance, doubling the voltage doubles the current to {2*b} A."
        return f"A resistor carries {b} A at {a*b} V. At the same temperature it is moved into a circuit with a {3*a*b} V supply.", "new current", 3*b, "A", f"First find R = {a*b}/{b} = {a} Ω. Then I = {3*a*b}/{a} = {3*b} A."
    if identifier == "series":
        if difficulty == "Multi-step":
            return f"A {a} Ω resistor and a {b} Ω resistor are in series across a {2*(a+b)} V source.", "circuit current", 2, "A", f"Series resistance is {a}+{b} = {a+b} Ω. The current is {2*(a+b)}/{a+b} = 2 A."
        lead = "Add the two resistances. " if difficulty == "Foundational" else ""
        return f"{lead}A {a} Ω resistor and a {b} Ω resistor are connected in series.", "equivalent resistance", a+b, "Ω", f"Series resistance is {a}+{b} = {a+b} Ω."
    if identifier == "parallel":
        r1, r2 = 2*a, 2*b
        if difficulty == "Multi-step":
            r1, r2 = 3*a, 6*a
            parallel = Fraction(r1*r2, r1+r2)
            series = a + b
            total = parallel + series
            supply = 2 * total
            drop = 2 * parallel
            setup = (f"A {series} Ω resistor is in series with a parallel pair of {r1} Ω and {r2} Ω. "
                     f"The supply is {render(supply)} V.")
            explanation = (f"The parallel pair reduces to {render(parallel)} Ω. Adding {series} Ω gives "
                           f"{render(total)} Ω, so the source current is 2 A. "
                           f"The voltage across the pair is 2 × {render(parallel)} = {render(drop)} V.")
            return setup, "voltage across the parallel pair", drop, "V", explanation
        lead = "Use 1/R = 1/R₁ + 1/R₂. " if difficulty == "Foundational" else ""
        result = Fraction(r1*r2, r1+r2)
        return f"{lead}Resistors of {r1} Ω and {r2} Ω are in parallel.", "equivalent resistance", result, "Ω", f"The reciprocal of the equivalent resistance is 1/{r1} + 1/{r2}, giving {render(result)} Ω."
    if identifier == "power":
        if difficulty == "Multi-step":
            voltage, power = 24*b, 12*b
            setup = f"A resistive device uses {power*a/1000:g} kWh over {a} hours at a steady {voltage} V."
            explanation = (f"P = E/t = {power} W after converting kWh to Wh. "
                           f"Then I = P/V = 1/2 A and R = V/I = {2*voltage} Ω.")
            return setup, "resistance of the device", 2*voltage, "Ω", explanation
        lead = "Use P = VI. " if difficulty == "Foundational" else ""
        return f"A device draws {b} A while connected to {a*10} V. {lead}".strip(), "electric power", a*b*10, "W", f"P = VI = {a*10} × {b} = {a*b*10} W."
    if identifier == "voltage":
        if difficulty == "Multi-step":
            return f"Moving {b} C between two points takes {a*b} J. The potential difference stays the same.", "work needed to move 3 C", 3*a, "J", f"V = W/Q = {a*b}/{b} = {a} V. Moving 3 C therefore takes {3*a} J."
        lead = "Use V = W/Q. " if difficulty == "Foundational" else ""
        return f"{lead}Moving {b} C between two points takes {a*b} J.", "potential difference", a, "V", f"V = W/Q = {a*b}/{b} = {a} V."
    if identifier == "heat":
        if difficulty == "Multi-step":
            return f"A {a} Ω resistor has {a*b} V across it for 5 s.", "heat produced", b*b*a*5, "J", f"I = V/R = {b} A. Then H = I²Rt = {b}² × {a} × 5 = {b*b*a*5} J."
        lead = "Use H = I²Rt. " if difficulty == "Foundational" else ""
        return f"{lead}A current of {b} A flows through a {a} Ω resistor for 5 s.", "heat produced", b*b*a*5, "J", f"H = I²Rt = {b}² × {a} × 5 = {b*b*a*5} J."
    if identifier == "resistivity":
        if difficulty == "Multi-step":
            return f"A wire has resistance {a*b} Ω. A wire of the same material and temperature has {b} times its length and {a} times its cross-sectional area.", "new resistance", b*b, "Ω", f"Resistance is proportional to length and inversely proportional to area. The new resistance is {a*b} × {b}/{a} = {b*b} Ω."
        lead = "At fixed length and area, resistance is proportional to resistivity. " if difficulty == "Foundational" else ""
        return f"{lead}Two wires have the same length and area. The first has resistance {a} Ω. The second material has {b} times the resistivity of the first.", "resistance of the second wire", a*b, "Ω", f"For equal length and area, resistance scales with resistivity, giving {a} × {b} = {a*b} Ω."
    return None


def build_item(identifier, difficulty, multiple, variant):
    rng = random.Random(f"{identifier}:{difficulty}:{multiple}:{variant}")
    if identifier == "wire":
        pieces = 2 + variant % 4
        original = (7 + variant % 5) * pieces
        piece = Fraction(original, pieces)
        parallel = piece / pieces
        stem = (f"A uniform wire has a resistance of {original} Ω. It is cut into {pieces} equal lengths. "
                "All pieces remain at the original temperature.")
        explanation = (f"Resistance is proportional to length for the same material and cross-section, "
                       f"so each equal piece has {original}/{pieces} = {render(piece)} Ω.")
        if difficulty == "Multi-step":
            stem += " All the pieces are then connected in parallel."
            explanation += (f" Dividing the resistance of one piece by {pieces} gives "
                            f"{render(parallel)} Ω for the parallel combination.")
            if multiple:
                stem += " Which statements are correct?"
                choices = [(f"Each piece has a resistance of {render(piece)} Ω.", True),
                           (f"The parallel combination has a resistance of {render(parallel)} Ω.", True),
                           (f"Reconnecting all pieces in series would give {render(piece)} Ω.", False),
                           (f"The parallel combination has a resistance of {original} Ω.", False)]
                explanation += f" In series the pieces would add up to {original} Ω."
            else:
                stem += " What is the equivalent resistance?"
                choices = [(f"{render(value)} Ω", value == parallel)
                           for value in (parallel, piece, original, original * pieces)]
        elif multiple:
            stem += " Which statements about the pieces are correct?"
            choices = [(f"Each piece has a resistance of {render(piece)} Ω.", True),
                       ("The material's resistivity is unchanged.", True),
                       (f"Each piece has a resistance of {original} Ω.", False),
                       ("The cross-sectional area of each piece is smaller than before cutting.", False)]
            explanation += " Cutting the wire changes its length while preserving its material and cross-section."
        else:
            if difficulty == "Foundational":
                stem += " Use the proportionality between resistance and length."
            stem += " What is the resistance of one piece?"
            choices = [(f"{render(value)} Ω", value == piece)
                       for value in (piece, parallel, original, original * pieces)]
    elif identifier == "power" and difficulty == "Foundational":
        device = ("An indicator", "A lamp", "A buzzer", "A heating element")[variant % 4]
        stem = f"{device} operates at a steady input power of 1 W."
        explanation = "Electrical power is energy transferred per unit time. A watt is one joule per second, and P = VI."
        choices = [("It transfers 1 J of electrical energy each second.", True),
                   ("It transfers 1 J of electrical energy each minute.", False),
                   ("Its current must be 1 A at every voltage.", False)]
        if multiple:
            stem += " Which statements are true?"
            choices.append(("If the potential difference is 2 V, the current is 0.5 A.", True))
            explanation += " At 2 V, I = P/V = 0.5 A."
        else:
            stem += " What does this rating tell you?"
            choices.append(("Its resistance must be 1 Ω.", False))
    elif identifier == "resistivity" and difficulty == "Application":
        wire = ("copper", "nickel", "iron", "aluminium")[variant % 4]
        stem = (f"A learner records resistance R in ohms, cross-sectional area A in square metres, "
                f"and length L in metres for a {wire} wire.")
        explanation = "ρ = RA/L, so its unit is Ω × m²/m = Ω·m."
        if multiple:
            stem += " Which conclusions about resistivity ρ are correct?"
            choices = [("ρ = RA/L", True), ("Its SI unit is Ω·m.", True),
                       ("ρ = RL/A", False), ("Its SI unit is Ω/m.", False)]
        else:
            stem += " Which expression and SI unit are both correct for resistivity ρ?"
            choices = [("RA/L in Ω·m", True), ("RA/L in Ω/m", False),
                       ("RL/A in Ω·m", False), ("RL/A in Ω/m", False)]
    elif (result := calculation(identifier, difficulty, variant)) is not None:
        setup, quantity, answer, unit, explanation = result
        value = render(answer)
        distractors = rng.sample([answer/2 if isinstance(answer, Fraction) else Fraction(answer, 2),
                                  answer*2, answer*3, answer*4], 3)
        if multiple:
            stem = f"{setup} Which statements are true?"
            choices = [(f"The {quantity} is {value} {unit}.", True),
                       (f"The {quantity} is {render(distractors[0])} {unit}.", False),
                       (f"The {quantity} is {render(distractors[1])} {unit}.", False)]
            if identifier == "parallel" and difficulty == "Multi-step":
                fact = "The current drawn from the source is 2 A."
            else:
                fact = {
                    "Ω": "Resistance is measured in ohms.",
                    "A": "Current is measured in amperes.",
                    "W": "Power is measured in watts.",
                    "V": "Potential difference is measured in volts.",
                    "J": "Energy and work are measured in joules.",
                }[unit]
            choices.append((fact, True))
            explanation += " " + fact
        else:
            stem = f"{setup} What is the {quantity}?"
            choices = [(f"{value} {unit}", True)]
            choices.extend((f"{render(number)} {unit}", False) for number in distractors)
    elif identifier == "circuit":
        component = ("lamp", "buzzer", "small motor", "indicator")[variant % 4]
        setup = f"A battery, a switch and a {component} form a single closed loop. The switch is opened."
        explanation = f"Opening the switch breaks the conducting path, so current through the {component} stops."
        if difficulty == "Multi-step":
            setup += " A conducting wire is then connected across the two terminals of the open switch."
            explanation += f" The added wire bridges the break and restores a closed path through the {component}."
            if multiple:
                stem = setup + " Which statements are true?"
                choices = [(text, i < 2) for i, text in enumerate((
                    f"Current through the {component} stops before the wire is connected.",
                    f"Current through the {component} resumes after the wire is connected.",
                    "The battery becomes disconnected when the wire is connected.",
                    "The current reverses direction when the wire is connected.",
                ))]
            else:
                stem = setup + f" What happens to the current through the {component}?"
                choices = [(text, i == 0) for i, text in enumerate((
                    "It stops and then resumes.", "It continues throughout.", "It stops and stays off.",
                    "It reverses direction when the wire is connected.",
                ))]
        elif difficulty == "Application":
            setup = f"A battery and a {component} are wired in a single loop. A connection comes loose."
            explanation = f"The loose connection breaks the conducting path, so current through the {component} stops."
            if multiple:
                stem = setup + " Which statements are true?"
                choices = [(text, i < 2) for i, text in enumerate((
                    "The loop no longer provides a complete conducting path.",
                    f"The current through the {component} stops.",
                    "The battery now drives current in the opposite direction.",
                    "The current continues because the battery is still present.",
                ))]
            else:
                stem = setup + f" Why does the {component} stop receiving current?"
                choices = [(text, i == 0) for i, text in enumerate((
                    "The conducting path is incomplete.", "The battery’s terminals reverse.",
                    "The connection increases the supply voltage.", "The loop now provides two paths.",
                ))]
        elif multiple:
            stem = setup + " Which statements are true?"
            choices = [(text, i < 2) for i, text in enumerate((
                "The conducting path is broken.", f"The current through the {component} stops.",
                f"The current through the {component} stays the same.", "The switch reverses the current.",
            ))]
        else:
            stem = setup + f" What happens to the current through the {component}?"
            choices = [(text, i == 0) for i, text in enumerate((
                "It stops.", "It reverses direction.", "It doubles.", "It stays at its initial value.",
            ))]
    else:
        return None
    rng.shuffle(choices)
    return dict(stem=stem, options=[text for text, _ in choices],
                correct=[i for i, (_, right) in enumerate(choices) if right],
                explanation=explanation)

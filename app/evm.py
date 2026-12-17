"""Cumulative earned value calculations for a synthetic monthly close."""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .storage import read_json

FIELDS = ("budget_at_completion", "planned_value", "earned_value", "actual_cost_to_date")
Status = Literal["Green", "Amber", "Red", "Unknown"]


class Template(BaseModel):
    calculation: Literal["evm_v1"]
    description: str
    fields: dict[str, list[Literal["confirmed"]]]
    green: Decimal = Field(gt=0)
    amber: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def check(self):
        if set(self.fields) != set(FIELDS) or self.green <= self.amber:
            raise ValueError("Invalid EVM fields or thresholds")
        return self


def template():
    return Template.model_validate(read_json("templates/evm.json"))


class Figures(BaseModel):
    budget_at_completion: Decimal | None = None
    planned_value: Decimal | None = None
    earned_value: Decimal | None = None
    actual_cost_to_date: Decimal | None = None
    spi: Decimal | None = None
    cpi: Decimal | None = None
    sv: Decimal | None = None
    cv: Decimal | None = None
    eac: Decimal | None = None
    vac: Decimal | None = None
    status: Status = "Unknown"


def calculate(values, config=None):
    """Compare unrounded ratios. Algebraically cancel CPI before dividing for EAC."""
    config = config or template()
    inputs = {}
    for field in FIELDS:
        value = values.get(field)
        if value is not None:
            value = Decimal(str(value))
            if not value.is_finite() or value < 0:
                value = None
        inputs[field] = value
    result = Figures(**inputs)
    if None in inputs.values():
        return result
    bac, pv, ev, ac = inputs.values()
    with localcontext() as ctx:
        ctx.prec = 60
        ctx.rounding = ROUND_HALF_UP
        cents = Decimal("0.01")
        index = Decimal("0.001")
        result.sv = (ev - pv).quantize(cents)
        result.cv = (ev - ac).quantize(cents)
        if pv:
            result.spi = (ev / pv).quantize(index)
        if ac:
            result.cpi = (ev / ac).quantize(index)
        if ev and ac:
            projection = bac * ac / ev
            result.eac = projection.quantize(cents)
            result.vac = (bac - projection).quantize(cents)
        if pv and ac and ev:
            denominator = max(pv, ac)
            if ev >= config.green * denominator:
                result.status = "Green"
            elif ev >= config.amber * denominator:
                result.status = "Amber"
            else:
                result.status = "Red"
    return result


def hidden_issue(reported, calculated):
    return reported == "Green" and calculated == "Red"


def assumptions(config):
    return (f"{config.description} Green if both indices ≥ {config.green}, "
            f"Amber if the lower index is ≥ {config.amber} but below {config.green}, "
            "otherwise Red. Missing or undefined results are Unknown. "
            "SPI = EV / PV, CPI = EV / AC, SV = EV − PV, CV = EV − AC, "
            "EAC = BAC / unrounded CPI, VAC = BAC − EAC. "
            "EAC is a projection if current cost efficiency continues. "
            "Portfolio ratios use summed inputs. Hidden issues flag PM Green and EVM Red "
            "for review. They imply no finding of misreporting or prediction of failure.")

"""Deterministic synthetic supplier message generator for research simulations.

Adheres strictly to ARCHITECTURE.md §13.3 and Prompt 5 Section 6:
- Purely for controlled research experimentation; all outputs explicitly flagged is_synthetic=True.
- Disruption probability p_event (default 0.15) and explicit delay probability p_explicit (default 0.60).
- Confirmed delays: delta_L ~ DiscreteUniform(1, 4) days explicitly rendered in text.
- Potential disruptions: latent true delay ~ TruncatedPoisson(lam=2.0, max=6) kept strictly
  latent in ground_truth_delay_days and NEVER revealed in the message text.
- Fully reproducible using configured random seed (RANDOM_SEED = 42).
"""

from datetime import date
from pathlib import Path
from typing import Final, List, Optional, Sequence
import numpy as np
import pandas as pd

from src.config import DATA_SYNTHETIC_DIR, RANDOM_SEED
from src.supplier_risk.models import RiskStatus, SyntheticMessageRecord

# Controlled message templates
CONFIRMED_DELAY_TEMPLATES: Final[List[str]] = [
    "Notice: Shipment delayed by {days} days due to logistics bottleneck.",
    "Delivery is postponed by {days} days because of carrier scheduling.",
    "The order will arrive {days} days later than expected.",
    "Dispatch has been delayed for {days} working days.",
    "Due to transit bottlenecks, there is a delay of {days} days on your order.",
]

POTENTIAL_DISRUPTION_TEMPLATES: Final[List[str]] = [
    "Port congestion may affect shipment schedules this week.",
    "Severe weather conditions along the transit route could disrupt transportation.",
    "Customs inspection is pending at the terminal and may delay dispatch.",
    "Our regional manufacturing facility is experiencing a supply bottleneck.",
    "A transport union strike is expected next week, potentially impacting deliveries.",
    "Upstream component shortages may cause supply chain disruptions.",
]

NORMAL_STATUS_TEMPLATES: Final[List[str]] = [
    "Your order has been dispatched and is currently in transit.",
    "Shipment is progressing on schedule without issues.",
    "Delivery is expected on time as planned.",
    "The shipment is in transit and tracking normally.",
    "All items have been processed and dispatched on schedule.",
]


class SyntheticSupplierMessageGenerator:
    """Generates reproducible supplier messages for Policy C inventory simulations.

    Preserves strict separation between visible text (consumed by the parser)
    and latent simulation ground truth (used exclusively by the simulator to verify arrivals).
    """

    def __init__(
        self,
        seed: int = RANDOM_SEED,
        p_event: float = 0.15,
        p_explicit: float = 0.60,
    ) -> None:
        if not (0.0 <= p_event <= 1.0):
            raise ValueError(f"p_event must be in [0, 1], got {p_event}")
        if not (0.0 <= p_explicit <= 1.0):
            raise ValueError(f"p_explicit must be in [0, 1], got {p_explicit}")

        self.seed: int = seed
        self.p_event: float = p_event
        self.p_explicit: float = p_explicit
        self.rng: np.random.Generator = np.random.default_rng(seed)
        self._message_counter: int = 0

    def generate_message(
        self,
        supplier_id: str,
        sent_date: date,
        sku_id: Optional[str] = None,
        force_status: Optional[RiskStatus] = None,
        force_delay_days: Optional[int] = None,
    ) -> SyntheticMessageRecord:
        """Generate a single synthetic message record.

        Parameters
        ----------
        supplier_id : str
            Supplier sending the message.
        sent_date : date
            Date of message dispatch.
        sku_id : Optional[str]
            Associated product SKU, if order-specific.
        force_status : Optional[RiskStatus]
            Optional manual override for scenario testing.
        force_delay_days : Optional[int]
            Optional manual override for latent delay duration.

        Returns
        -------
        SyntheticMessageRecord
            Record containing visible message_text and hidden ground_truth_delay_days.
        """
        self._message_counter += 1
        msg_id = f"SYNTH_MSG_{self.seed}_{self._message_counter:06d}"

        # 1. Determine status
        if force_status is not None:
            status = RiskStatus(force_status)
        else:
            is_disruption = self.rng.random() < self.p_event
            if not is_disruption:
                status = RiskStatus.NORMAL_STATUS
            else:
                is_explicit = self.rng.random() < self.p_explicit
                status = (
                    RiskStatus.CONFIRMED_DELAY
                    if is_explicit
                    else RiskStatus.POTENTIAL_DISRUPTION
                )

        # Validate force_delay_days if provided (Prompt 5.2 Section 3: Reject zero, negative, and invalid values)
        validated_forced_delay: Optional[int] = None
        if force_delay_days is not None:
            if isinstance(force_delay_days, bool) or not isinstance(
                force_delay_days, (int, float, np.integer, np.floating)
            ):
                raise ValueError(
                    f"force_delay_days must be a valid numeric integer (>= 1), got {type(force_delay_days).__name__}: {force_delay_days!r}"
                )
            if not np.isfinite(force_delay_days) or float(force_delay_days) != int(force_delay_days):
                raise ValueError(
                    f"force_delay_days must be an integer, got: {force_delay_days!r}"
                )
            forced_val = int(force_delay_days)
            if forced_val <= 0:
                raise ValueError(
                    f"force_delay_days must be a strictly positive integer (>= 1), got {forced_val}. "
                    "Zero and negative delay values are rejected rather than clamped."
                )
            if status == RiskStatus.NORMAL_STATUS:
                raise ValueError(
                    f"Cannot force positive delay ({forced_val} days) when status is NORMAL_STATUS."
                )
            validated_forced_delay = forced_val

        # 2. Determine delay and render text
        if status == RiskStatus.CONFIRMED_DELAY:
            if validated_forced_delay is not None:
                delay_days = validated_forced_delay
            else:
                # Delta L_true ~ DiscreteUniform(1, 4) days
                delay_days = int(self.rng.integers(1, 5))

            tmpl_idx = int(self.rng.integers(0, len(CONFIRMED_DELAY_TEMPLATES)))
            text = CONFIRMED_DELAY_TEMPLATES[tmpl_idx].format(days=delay_days)

        elif status == RiskStatus.POTENTIAL_DISRUPTION:
            if validated_forced_delay is not None:
                delay_days = validated_forced_delay
            else:
                # Latent true delay ~ TruncatedPoisson(lam=2.0, support=[1, 6])
                # Uses standard rejection sampling to preserve exact conditional probabilities
                while True:
                    poisson_sample = int(self.rng.poisson(lam=2.0))
                    if 1 <= poisson_sample <= 6:
                        delay_days = poisson_sample
                        break

            # Render qualitative warning WITHOUT numerical delay!
            tmpl_idx = int(self.rng.integers(0, len(POTENTIAL_DISRUPTION_TEMPLATES)))
            text = POTENTIAL_DISRUPTION_TEMPLATES[tmpl_idx]

        else:  # NORMAL_STATUS
            delay_days = 0
            tmpl_idx = int(self.rng.integers(0, len(NORMAL_STATUS_TEMPLATES)))
            text = NORMAL_STATUS_TEMPLATES[tmpl_idx]

        return SyntheticMessageRecord(
            message_id=msg_id,
            supplier_id=str(supplier_id),
            sku_id=str(sku_id) if sku_id else None,
            sent_date=sent_date,
            message_text=text,
            ground_truth_status=status,
            ground_truth_delay_days=delay_days,
            is_synthetic=True,
        )

    def generate_batch(
        self,
        supplier_ids: Sequence[str],
        dates: Sequence[date],
        sku_ids: Optional[Sequence[str]] = None,
    ) -> List[SyntheticMessageRecord]:
        """Generate a series of synthetic messages across suppliers and dates."""
        records: List[SyntheticMessageRecord] = []
        for d in dates:
            for s_id in supplier_ids:
                chosen_sku = None
                if sku_ids:
                    sku_idx = int(self.rng.integers(0, len(sku_ids)))
                    chosen_sku = sku_ids[sku_idx]

                rec = self.generate_message(supplier_id=s_id, sent_date=d, sku_id=chosen_sku)
                records.append(rec)
        return records

    @staticmethod
    def save_to_csv(
        records: Sequence[SyntheticMessageRecord],
        output_path: Path = DATA_SYNTHETIC_DIR / "synthetic_supplier_messages.csv",
    ) -> Path:
        """Export generated synthetic records to CSV."""
        output_path = Path(output_path).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        rows = [r.to_dict() for r in records]
        df = pd.DataFrame(rows)
        df.to_csv(output_path, index=False)
        return output_path


if __name__ == "__main__":
    import argparse

    cli_parser = argparse.ArgumentParser(
        description="Generate synthetic supplier messages for Policy C inventory simulations."
    )
    cli_parser.add_argument("--count", type=int, default=10, help="Number of messages to generate")
    cli_parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="Random seed for reproducibility")
    cli_parser.add_argument(
        "--output",
        type=str,
        default=str(DATA_SYNTHETIC_DIR / "synthetic_supplier_messages.csv"),
        help="Path to save synthetic messages CSV",
    )
    args = cli_parser.parse_args()

    generator = SyntheticSupplierMessageGenerator(seed=args.seed)
    synthetic_records = [
        generator.generate_message(
            supplier_id=f"SUP_{(i % 3) + 1:02d}",
            sent_date=date(2021, 6, 1 + (i % 25)),
        )
        for i in range(args.count)
    ]
    saved_csv = SyntheticSupplierMessageGenerator.save_to_csv(synthetic_records, Path(args.output))
    print(f"\n[INFO] Generated {len(synthetic_records)} synthetic messages saved to: {saved_csv}")
    for rec in synthetic_records[:5]:
        print(
            f"  [{rec.ground_truth_status.value:<20}] "
            f"(Latent Delay: {rec.ground_truth_delay_days}d) -> \"{rec.message_text}\""
        )

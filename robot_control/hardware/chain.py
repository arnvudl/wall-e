"""Diagnosis of the daisy-chained servo bus: which motors answer, and what the
pattern of missing ones most likely means."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExpectedMotor:
    name: str
    id: int
    model: int


@dataclass(frozen=True)
class MotorStatus:
    name: str
    id: int
    found: bool
    model_ok: bool
    found_model: int | None


@dataclass(frozen=True)
class ChainDiagnosis:
    statuses: list[MotorStatus]
    advice: list[str]

    @property
    def ok(self) -> bool:
        return all(s.found and s.model_ok for s in self.statuses)


def diagnose_chain(expected: list[ExpectedMotor], found: dict[int, int]) -> ChainDiagnosis:
    """`expected` is in physical chain order (base first, gripper last);
    `found` maps each answering ID to its model number."""
    statuses = [
        MotorStatus(
            name=m.name,
            id=m.id,
            found=m.id in found,
            model_ok=found.get(m.id) == m.model if m.id in found else False,
            found_model=found.get(m.id),
        )
        for m in expected
    ]

    missing = [s for s in statuses if not s.found]
    wrong_model = [s for s in statuses if s.found and not s.model_ok]
    advice: list[str] = []

    if not missing and not wrong_model:
        advice.append(f"Chaîne OK : les {len(statuses)} moteurs répondent.")
        return ChainDiagnosis(statuses, advice)

    if len(missing) == len(statuses):
        advice.append(
            "Aucun moteur ne répond : vérifiez l'alimentation de la carte (branchée et allumée), "
            "le câble USB, et que le port est le bon (so101 ports)."
        )
    elif missing:
        names = ", ".join(f"'{s.name}' (ID {s.id})" for s in missing)
        advice.append(f"Moteurs qui ne répondent pas : {names}.")

        first_missing_index = statuses.index(missing[0])
        is_tail = all(not s.found for s in statuses[first_missing_index:])
        if is_tail and first_missing_index > 0:
            last_found = statuses[first_missing_index - 1]
            advice.append(
                f"La chaîne semble coupée après '{last_found.name}' : vérifiez le câble 3 broches entre "
                f"'{last_found.name}' et '{missing[0].name}', puis le moteur '{missing[0].name}' lui-même."
            )
        else:
            advice.append(
                "Des moteurs répondent avant et après les manquants : leur ID n'est probablement pas "
                "configuré (un moteur neuf a l'ID 1 par défaut). Lancez : "
                "so101 motors --id <id> --setup"
            )

    for s in wrong_model:
        advice.append(
            f"Le moteur '{s.name}' (ID {s.id}) répond avec un modèle inattendu ({s.found_model}) : "
            "ce n'est pas un STS3215, vérifiez la pièce."
        )

    return ChainDiagnosis(statuses, advice)

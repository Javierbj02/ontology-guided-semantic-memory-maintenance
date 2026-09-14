from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional, Any
from owlready2 import Thing

from validator import provenance as prov

Triple = Tuple[str, str, str]

# Transient proposal tag; persistent provenance is stored separately in the ABox.
HYPOTHESIS_TAG = "generated_hypothesis"

# Index 0 excludes undated stored events from every candidate window.
STORED_EVENT_STEP = 0


@dataclass
class Explanation:
    retract: Triple
    event_iri: str
    event_name: str
    reason: str
    support_standing: str = "stored evidence"
    support_provenance: Optional[str] = None
    support_status: Optional[str] = None


class causal_validator:

    def __init__(self,
                runtime: Any,
                event_class_qnames: Optional[List[str]] = None,
                participant_prop_names: Optional[List[str]] = None,
                location_prop_names: Optional[List[str]] = None,
                change_event_class_qname: Optional[str] = None,
                strict_object_loss_mode: bool = False,
                policy=None,
                track_provenance: bool = False,
                enforce_provenance: bool = True):

        self.rt = runtime
        self.track_provenance = track_provenance
        self.enforce_provenance = enforce_provenance

        self.event_class_qnames = event_class_qnames or ["SOMA.Event", "DUL.Event", "DUL.Action"]
        self.event_type_prop_names = ["classifies", "isOccurrenceOf", "executesTask"]
        self._event_root_classes = None

        self.change_event_class_qname = change_event_class_qname or "SOMA.ChangeDisappearanceEvent"

        self.participant_prop_names = participant_prop_names or ["hasParticipant"]
        self.location_prop_names = location_prop_names or ["hasLocation", "occursIn"]
        self.causal_prop_names = ["causes"]

        self.strict_object_loss_mode = strict_object_loss_mode
        self.policy = policy

        trigger = getattr(policy, "trigger", None)
        self.trigger_predicate = getattr(trigger, "predicate", None) or "DUL.hasLocation"
        self.trigger_mode = getattr(trigger, "mode", None) or "retract"
        self.trigger_object_names = set(getattr(trigger, "object_names", None) or ())
        self.anchor_class = getattr(policy, "anchor_class", None) or "PhysicalObject"
        self.support_anchor = getattr(policy, "support_anchor", None) or "affected_entity"
        # An empty string disables the resource filter; None selects the default.
        _resource_class = getattr(policy, "shared_resource_class", None)
        self.shared_resource_class = (
            "PhysicalObject" if _resource_class is None else _resource_class)
        self.support_requires_spatial = (
            True if policy is None
            else getattr(policy, "support_requires_spatial", True)
        )
        self.support_requires_event_type = (
            True if policy is None
            else getattr(policy, "support_requires_event_type", True)
        )
        self.support_requires_link = (
            True if policy is None
            else getattr(policy, "support_requires_link", True)
        )
        _window = getattr(policy, "candidate_window", None)
        self.candidate_window = 2 if _window is None else _window
        self.adequacy_anchor = getattr(policy, "adequacy_anchor", None)
        self.adequacy_resource_class = getattr(policy, "adequacy_resource_class", None)
        self.allowed_object_loss_event_types = (
            set(policy.allowed_event_types()) if policy is not None
            else {"Task_TakeMedicine"}
        )
        self.required_object_loss_participants = (
            set(policy.required_participants()) if policy is not None
            else {"Agent_Nurse"}
        )
        self.gate_trace: List[Dict[str, Any]] = []

        self.event_birth_step: Dict[Thing, int] = {}
        self.event_tags: Dict[Thing, List[str]] = {}


    def _get_event_roots(self):
        if self._event_root_classes is None:
            roots = []
            for qn in self.event_class_qnames:
                cls = self.rt._get_class(qn)
                if cls is not None:
                    roots.append(cls)
            self._event_root_classes = roots
        return self._event_root_classes

    def _is_event_class(self, cls):
        roots = self._get_event_roots()
        if not roots:
            return False


        for root in roots:
            if root in cls.ancestors():
                return True
        return False
    
    def _is_instance_of(self, inst: Thing, class_local: str) -> bool:
        cls = getattr(self.rt.ns, class_local, None)
        if cls is None:
            return False
        try:
            return cls in inst.is_a or cls in inst.INDIRECT_is_a
        except Exception:
            return False

    def _requires_object_anchor(self, subj: Thing) -> bool:
        return self._is_instance_of(subj, self.anchor_class)
    

    def _is_action_instance(self, ev: Thing) -> bool:
        return self._is_instance_of(ev, "Action")


    def _hypothesis_conjuncts(self, ev: Thing, subj: Thing, old_loc: Thing,
                              step_index: int) -> dict:
        """Return each adequacy verdict; None marks a conjunct disabled by the policy."""
        pol = self.policy
        temporal = spatial = participant = None
        if pol is None or pol.adequacy_requires_temporal_fit:
            temporal = bool(self._when_ok(ev, step_index))
        if pol is None or pol.adequacy_requires_spatial_fit:
            spatial = bool(self._where_ok(ev, old_loc))
        if pol is None or pol.adequacy_requires_affected_object:
            participant = bool(self._who_shared(
                ev, subj,
                anchor=self.adequacy_anchor,
                resource_class=self.adequacy_resource_class,
            ))
        return {"temporal": temporal, "spatial": spatial,
                "participant": participant}

    def _hypothesis_adequate(self, ev: Thing, subj: Thing, old_loc: Thing,
                             step_index: int) -> bool:
        """Check hypothesis adequacy without requiring a licensed evidence pattern."""
        conj = self._hypothesis_conjuncts(ev, subj, old_loc, step_index)
        return all(v for v in conj.values() if v is not None)


    def _record_gate(self, ev: Thing, checks: dict):
        self.gate_trace.append({
            "event": getattr(ev, "name", "?"),
            **checks,
        })


    def _strong_object_loss_ok(self, ev: Thing, subj: Thing, old_loc: Thing, step_index: int) -> bool:
        if not self._when_ok(ev, step_index):
            return False

        if self.support_requires_spatial and not self._where_ok(ev, old_loc):
            return False

        if not self._is_action_instance(ev):
            return False

        event_type_names = set(self._get_event_types(ev))
        if not (event_type_names & self.allowed_object_loss_event_types):
            return False

        if not self._who_shared(ev, subj):
            return False

        participants = self._get_participants(ev)
        participant_names = {p.name for p in participants}
        if not self.required_object_loss_participants.issubset(participant_names):
            return False

        return True
    
    
    def _assert_causal_link(self, cause_ev: Thing, observed_ev: Thing) -> bool:
        for pname in self.causal_prop_names:
            prop = getattr(self.rt.ns, pname, None)
            if prop is None:
                continue
            try:
                col = getattr(cause_ev, prop.name)
            except Exception:
                continue
            if observed_ev not in col:
                col.append(observed_ev)
            # An existing link also counts as committable during re-validation.
            return True
        return False

    def _create_change_event(self, change: Triple, step_index: int) -> Thing:
        s, p, o = change
        subj = self.rt._get_entity(s)
        old_loc = self.rt._get_entity(o) if self.support_requires_spatial else None

        change_cls = self.rt._get_class(self.change_event_class_qname)
        if change_cls is None:
            change_cls = self.rt._get_class("SOMA.Event") or Thing

        with self.rt.onto:
            ev_name = f"Ep_{step_index}_{s}_{p.split('.')[-1]}_{o}"
            ev_name = ev_name.replace(".", "_")
            ep = change_cls(ev_name)

            if subj is not None:
                for pname in self.participant_prop_names:
                    prop = getattr(self.rt.ns, pname, None)
                    if prop is not None:
                        getattr(ep, prop.name).append(subj)
                        break

            if old_loc is not None:
                for pname in self.location_prop_names:
                    prop = getattr(self.rt.ns, pname, None)
                    if prop is not None:
                        getattr(ep, prop.name).append(old_loc)
                        break

        # The reified change event is inferred from the observation.
        if self.track_provenance:
            prov.infer(self.rt, ep, source="validator")

        return ep

    def register_new_types(self, step: Any, step_index: int):
        for inst_name, class_qn in step.types:
            cls = self.rt._get_class(class_qn)
            if cls is None:
                continue
            if not self._is_event_class(cls):
                continue

            inst = self.rt._get_entity(inst_name)
            if inst is None:
                continue
            if inst not in self.event_birth_step:
                self.event_birth_step[inst] = step_index
                self.event_tags[inst] = list(getattr(step, "tags", []) or [])

    def seed_stored_events(self):
        """Register loaded events with their persisted sequence indices."""
        seeded = 0
        undated = 0
        for cls in self._get_event_roots():
            try:
                instances = list(cls.instances())
            except Exception:
                continue
            for inst in instances:
                if inst in self.event_birth_step:
                    continue
                idx = prov.sequence_index(self.rt, inst)
                if idx is None:
                    undated += 1
                self.event_birth_step[inst] = (
                    STORED_EVENT_STEP if idx is None else idx)
                self.event_tags[inst] = []
                seeded += 1
        if seeded:
            print(f"[Validator] {seeded} stored event(s) registered from memory"
                  + (f", {undated} without a recorded position" if undated else ""))
        return seeded

    def _provenance_of(self, ev: Thing) -> Tuple[Optional[str], Optional[str]]:
        if not self.track_provenance:
            return None, None
        return prov.read(self.rt, ev)

    def _is_hypothesis_under_test(self, ev: Thing) -> bool:
        return HYPOTHESIS_TAG in (self.event_tags.get(ev, []) or [])

    def _stored_evidence_admissible(self, ev: Thing) -> bool:
        """Apply provenance restrictions to stored evidence, exempting the proposal under test."""
        if not self.track_provenance or not self.enforce_provenance:
            return True
        if self._is_hypothesis_under_test(ev):
            return True
        provenance, status = self._provenance_of(ev)
        return prov.licenses_support(provenance, status)

    def _triggered_changes(self, step: Any) -> List[Triple]:
        source = step.retracts if self.trigger_mode == "retract" else step.asserts
        want = self.trigger_predicate.split(".")[-1]
        out: List[Triple] = []
        for triple in source or []:
            _s, p, o = triple
            if p.split(".")[-1] != want:
                continue
            if self.trigger_object_names and \
                    str(o).split(".")[-1] not in self.trigger_object_names:
                continue
            out.append(triple)
        return out

    def has_hl_changes(self, step: Any) -> bool:
        return bool(self._triggered_changes(step))

    def validate_step(self, step: Any, step_index: int):
        errors: List[str] = []
        explanations: List[Explanation] = []

        for change in self._triggered_changes(step):
            explained, exp = self._explain_change(change, step_index)
            if explained and exp is not None:
                explanations.append(exp)
            else:
                verb = "Retract" if self.trigger_mode == "retract" else "Assert"
                errors.append(
                    f"{verb} {change} in step '{step.name}' has no known causal explanation."
                )

        return errors, explanations
    
    
    def unregister_deleted(self, names: List[str]):
        locals_to_remove = {n.split(".")[-1] for n in names}
        to_remove = [e for e in self.event_birth_step.keys()
                    if getattr(e, "name", None) in locals_to_remove]
        for e in to_remove:
            del self.event_birth_step[e]
            print(f"[Validator] Removed event from birth map: {e.name}")


    def _explain_change(self, change: Triple, step_index: int) -> Tuple[bool, Optional[Explanation]]:
        ep = self._create_change_event(change, step_index)

        s, p, o = change
        subj = self.rt._get_entity(s)
        # For non-spatial families, o is the asserted value and spatial checks are disabled.
        old_loc = self.rt._get_entity(o)

        if subj is None:
            return False, None
        if self.support_requires_spatial and old_loc is None:
            return False, None

        candidate_events = self._get_candidate_events_upto(step_index)

        scored_candidates = []
        for ev in candidate_events:
            if "background" in (self.event_tags.get(ev, []) or []):
                continue

            if ev is subj:
                continue

            if not self._stored_evidence_admissible(ev):
                provenance, status = self._provenance_of(ev)
                self._record_gate(ev, {
                    "adequate": False,
                    "licensed_pattern": False,
                    "is_hypothesis": False,
                    "blocked_by_provenance": True,
                    "provenance": provenance,
                    "epistemic_status": status,
                })
                continue

            if self.strict_object_loss_mode and self._requires_object_anchor(subj):
                tags = self.event_tags.get(ev, []) or []
                is_hypothesis = HYPOTHESIS_TAG in tags

                conj = self._hypothesis_conjuncts(ev, subj, old_loc, step_index)

                if is_hypothesis:
                    ok = self._hypothesis_adequate(ev, subj, old_loc, step_index)
                    self._record_gate(ev, {
                        "adequate": ok,
                        "licensed_pattern": self._strong_object_loss_ok(
                            ev, subj, old_loc, step_index
                        ),
                        "is_hypothesis": True,
                        "adequacy_conjuncts": conj,
                    })
                else:
                    ok = self._strong_object_loss_ok(ev, subj, old_loc, step_index)
                    self._record_gate(ev, {
                        "adequate": self._hypothesis_adequate(
                            ev, subj, old_loc, step_index
                        ),
                        "licensed_pattern": ok,
                        "is_hypothesis": False,
                        "adequacy_conjuncts": conj,
                    })

                if not ok:
                    continue

                scored_candidates.append((2, ev, True))
                continue

            if not self._when_ok(ev, step_index):
                continue
            if self.support_requires_spatial and not self._where_ok(ev, old_loc):
                continue
            if self.support_requires_event_type and not self._has_event_type(ev):
                continue

            # C_part (Eq. 2): apply the participant anchor declared by the family.
            shared_obj = self._who_shared(ev, subj)
            if self._requires_object_anchor(subj) and not shared_obj:
                continue

            score = 2 if shared_obj else 1
            scored_candidates.append((score, ev, shared_obj))

        if not scored_candidates:
            return False, None


        scored_candidates.sort(
            key=lambda x: (x[0], self.event_birth_step.get(x[1], -1)), reverse=True)
        best_score, best_event, shared = scored_candidates[0]
        if best_event is None:
            return False, None
        
        
        # C_link (Eq. 2): the support relation must be expressible in the operational TBox.
        linked = self._assert_causal_link(best_event, ep)
        if self.support_requires_link and not linked:
            print(f"[CAUSAL-LINK] No causal property available to commit: "
                  f"{best_event.name} -> {ep.name}; change left unexplained")
            return False, None
        print(f"[CAUSAL-LINK] Added causal link: {best_event.name} -> {ep.name}")


        ep_name = ep.name
        e_name = best_event.name
        birth = self.event_birth_step.get(best_event, None)

        if birth is not None:
            if birth < step_index:
                when_txt = f"E precedes Ep (birth_step(E)={birth} < step(Ep)={step_index})"
            elif birth == step_index:
                when_txt = f"E is concurrent with Ep (birth_step(E)={birth} = step(Ep)={step_index})"
            else:
                when_txt = f"E occurs after Ep (birth_step(E)={birth} > step(Ep)={step_index})"
        else:
            when_txt = "E birth step is unknown"

        if self.support_requires_spatial:
            e_loc = self._get_location(best_event)
            where_ok = self._where_ok(best_event, old_loc)
            where_txt = (
                f"E and Ep share a compatible location: "
                f"loc(E)={self._fmt_entity(e_loc)}, loc(Ep)={self._fmt_entity(old_loc)} -> "
                + ("compatible" if where_ok else "not compatible")
            )
        else:
            where_txt = ("the policy for this family does not constrain location, "
                         "so no spatial comparison was made")

        participants_E = self._get_participants(best_event)
        if shared:
            who_txt = (
                f"E and Ep share the main participant: {self._fmt_entity(subj)} "
                f"(E participants: {', '.join(self._fmt_entity(p) for p in participants_E)})"
            )
        else:
            who_txt = (
                "E and Ep do not share the main participant; "
                f"E participants: {', '.join(self._fmt_entity(p) for p in participants_E)}; "
                f"Ep main participant: {self._fmt_entity(subj)}"
            )


        event_types = self._get_event_types(best_event)
        if event_types:
            how_txt = f"E is linked to operational type/task: {', '.join(event_types)}"
        else:
            how_txt = "E lacks an operational type/task anchor (classifies / isOccurrenceOf / executesTask)"

        reason = (
            f"Event {e_name} was selected as the cause of {ep_name} for change {change}:\n"
            f"- When: {when_txt}.\n"
            f"- Where: {where_txt}.\n"
            f"- Who: {who_txt}.\n"
            f"- How: {how_txt}."
        )

        is_hypothesis = self._is_hypothesis_under_test(best_event)
        support_provenance, support_status = self._provenance_of(best_event)
        exp = Explanation(
            retract=change,
            event_iri=best_event.iri,
            event_name=best_event.name,
            reason=reason + (
                "\n- Standing: hypothesis under test, admitted as compatible; "
                "this is not a claim that it occurred."
                if is_hypothesis else
                "\n- Standing: stored evidence."),
            support_standing=("hypothesis under test" if is_hypothesis
                              else "stored evidence"),
            support_provenance=support_provenance,
            support_status=support_status,
        )
        return True, exp


    def _get_candidate_events_upto(self, step_index: int,
                                   window: Optional[int] = None) -> List[Thing]:
        window = self.candidate_window if window is None else window
        lo = 1 if window < 0 else max(1, step_index - window)
        return [e for e, b_step in self.event_birth_step.items()
                if lo <= b_step <= step_index]

    def _when_ok(self, ev: Thing, ep_step: int) -> bool:
        b = self.event_birth_step.get(ev, None)
        return b is not None and b <= ep_step


    def _collect_locations(self, ent: Thing) -> List[Thing]:
        visited = set()
        frontier = [ent]
        locs = set()

        while frontier:
            cur = frontier.pop()
            if cur in visited:
                continue
            visited.add(cur)
            locs.add(cur)
            for pname in self.location_prop_names:
                prop = getattr(self.rt.ns, pname, None)
                if prop is None:
                    continue
                try:
                    vals = list(getattr(cur, prop.name))
                except AttributeError:
                    continue
                for v in vals:
                    if v not in visited:
                        frontier.append(v)
        return list(locs)


    def _get_location(self, ent: Thing) -> Optional[Thing]:
        for pname in self.location_prop_names:
            prop = getattr(self.rt.ns, pname, None)
            if prop is None:
                continue
            try:
                vals = list(getattr(ent, prop.name))
            except AttributeError:
                continue
            if vals:
                return vals[0]

        if ent in self.event_birth_step:
            participants = self._get_participants(ent)
            for part in participants:
                for pname in self.location_prop_names:
                    prop = getattr(self.rt.ns, pname, None)
                    if prop is None:
                        continue
                    try:
                        vals = list(getattr(part, prop.name))
                    except AttributeError:
                        continue
                    if vals:
                        return vals[0]

        return None


    def _where_ok(self, ev: Thing, ep_loc: Thing) -> bool:
        e_loc = self._get_location(ev)
        if e_loc is None:
            return False

        ep_locs = self._collect_locations(ep_loc)
        return e_loc in ep_locs


    def _get_participants(self, ev: Thing) -> List[Thing]:
        parts: List[Thing] = []
        for pname in self.participant_prop_names:
            prop = getattr(self.rt.ns, pname, None)
            if prop is None:
                continue
            try:
                vals = list(getattr(ev, prop.name))
            except AttributeError:
                continue
            parts.extend(vals)
        return parts
    
    def _fmt_entity(self, ent: Optional[Thing]) -> str:
        if ent is None:
            return "None"
        return ent.name

    def _get_event_types(self, ev: Thing) -> List[str]:
        type_names: List[str] = []
        for pname in self.event_type_prop_names:
            prop = getattr(self.rt.ns, pname, None)
            if prop is None:
                continue
            try:
                vals = list(getattr(ev, prop.name))
            except AttributeError:
                continue
            type_names.extend(v.name for v in vals)
        return type_names


    def _has_event_type(self, ev: Thing) -> bool:
        return len(self._get_event_types(ev)) > 0


    def _who_shared(self, ev: Thing, subj: Thing,
                    anchor: Optional[str] = None,
                    resource_class: Optional[str] = None) -> bool:
        anchor = self.support_anchor if anchor is None else anchor
        resource_class = (self.shared_resource_class if resource_class is None
                          else resource_class)
        participants = self._get_participants(ev)
        if anchor == "shared_participant":
            own = self._get_participants(subj)
            if not own:
                return False
            for p in own:
                if p not in participants:
                    continue
                if resource_class and not self._is_instance_of(p, resource_class):
                    continue
                return True
            return False
        return subj in participants
    
    
    def _who_anchor_ok(self, ev: Thing, subj: Thing, old_loc: Optional[Thing]) -> bool:
        participants = self._get_participants(ev)
        if subj in participants:
            return True
        if old_loc is not None and old_loc in participants:
            return True
        return False    



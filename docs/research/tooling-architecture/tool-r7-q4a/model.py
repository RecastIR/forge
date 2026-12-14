"""Read-only Python interpretation of the enrolled pair and its obligations."""
import hashlib
import json
from dataclasses import dataclass, field


class Invalid(ValueError):
    pass


def require(test, reason):
    if not test:
        raise Invalid(reason)


def number(text):
    require(text.isdigit() and len(text) <= 19 and int(text) < 2**63, "counter")
    return int(text)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate-key")
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def parse(raw):
    require(raw.isascii(), "non-ascii")
    try:
        obj = json.loads(raw, object_pairs_hook=unique, parse_int=number,
                         parse_float=number, parse_constant=number)
    except json.JSONDecodeError as exc:
        raise Invalid("json") from exc
    require(canonical(obj) == raw, "noncanonical")
    return obj


def digest(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def sha(value):
    return digest(canonical(value))


def same(actual, expected, reason):
    require(canonical(actual) == canonical(expected), reason)


def fields(record, names):
    require(type(record) is dict and set(record) == set(names.split()), "fields")


def empty():
    return dict(Borrow="", BorrowDeadline=0, Closed=False, Deadline=0, Grant=0, Holder="",
                Intent="", Last=0, PermitDeadline=0, Plan="", Producer="", Purpose="", Queue=[], Root="", Settled=False, Started=False, Tasks=[])


EXCLUSIONS = ["old-1", "old-2", "scratch-1", "scratch-2"]
ROOTS = {"alias-a":"root-a", "alias-b":"root-b", "alias-old-1":"old-1", "alias-old-2":"old-2"}


def validate_request(r):
    fields(r, "At Authorized Budget Cancelled Clock Deadline Grant Op Owner Plan Producer Proof Purpose Root Task Tx Version")
    for key, value in r.items():
        if key in ("At","Budget","Deadline","Grant","Version"):
            require(type(value) is int and 0 <= value < 2**63, "counter")
        elif key in ("Cancelled","Authorized"):
            require(type(value) is bool, "boolean")
        else:
            require(type(value) is str and value.isascii() and all(ch.isprintable() for ch in value), "identifier")
    require(r["Version"] == 1, "version")
    require(r["Tx"], "identifier")


def admit(state, r, generation, veto):
    """Derive the next disposition from the request, without any Go verdict."""
    validate_request(r)
    op, who, now = r["Op"], r["Task"], r["At"]
    tasks, queue = state["Tasks"], state["Queue"]
    if now < state["Last"] or r["Clock"] != "ticks":
        return "clock"
    state["Last"] = now
    if not all(r[k] for k in ("Tx","Task","Plan","Producer","Authorized")) or r["Owner"] != "owner-"+who:
        return "identity"
    queue[:] = [w for w in queue if w["Deadline"]>now or (w["Task"]==who and op=="dequeue")]
    if r["Cancelled"] and op not in ("withdraw","stop"):
        queue[:] = [w for w in queue if w["Task"]!=who]
        return "cancelled"
    if op == "register":
        if who == state["Holder"] and who not in tasks:
            return "reserved-task"
        if who in tasks:
            return "duplicate-task"
        if len(tasks) == 2:
            return "task-limit"
        tasks.append(who)
        return "registered"
    if who not in tasks:
        return "unregistered"
    waiting = next((item for item in queue if item["Task"] == who), None)
    if op == "leave":
        if waiting:
            return "queued-task"
        tasks.remove(who)
        return "left"
    if op == "withdraw":
        if not waiting:
            return "no-request"
        queue.remove(waiting)
        return "withdrawn"

    deadline = now + r["Budget"]
    valid = now < deadline <= r["Deadline"]
    root = ROOTS.get(r["Root"], r["Root"])
    if op in ("acquire","wait","dequeue"):
        if op == "dequeue":
            if not waiting or waiting != queue[0]:
                return "fifo"
            original = waiting["Original"]
            if sha(original) != r["Proof"] or any(original[k]!=r[k] for k in ("Plan","Root","Producer","Purpose")):
                return "queue-binding"
            # Continuation fields cannot resize the original authorization.
            deadline = waiting["Deadline"]
            if now >= deadline:
                queue.pop(0)
                return "expired"
            if veto:
                return "external-hold"
            if state["Holder"]:
                return "busy"
            queue.pop(0)
        else:
            if root.split("/")[0] in EXCLUSIONS:
                return "excluded-root"
            if root not in ("root-a","root-b") or r["Purpose"]!="build":
                return "root-or-purpose"
            if veto:
                return "external-hold"
            if not valid:
                return "budget"
            if who == state["Holder"]:
                return "already-held"
            if waiting:
                return "duplicate-request"
            if queue or state["Holder"]:
                if op=="wait":
                    queue.append(dict(Deadline=deadline,Original=r,Task=who))
                    return "queued"
                return "busy" if state["Holder"] else "fifo"
        state.update(Holder=who, Plan=r["Plan"], Producer=r["Producer"], Grant=generation, Root=root, Purpose=r["Purpose"], Deadline=deadline, Settled=False)
        return "granted"

    if who != state["Holder"]:
        return "foreign-owner"
    if r["Grant"] != state["Grant"]:
        return "stale-grant"
    if r["Producer"] != state["Producer"] or r["Plan"] != state["Plan"]:
        return "grant-binding"
    proof = r["Proof"]
    if op in ("borrow","permit","start"):
        if state["Closed"]:
            return "stopped"
        if veto:
            return "external-hold"
        if not valid or r["Deadline"] > state["Deadline"]:
            return "budget"
        if r["Root"] != state["Root"]+"/child" or r["Purpose"]!="compile":
            return "scope"
        if op=="borrow":
            if state["Borrow"]:
                return "borrow-open"
            state.update(Borrow=r["Tx"],BorrowDeadline=deadline)
            return "borrowed"
        if not state["Borrow"]:
            return "no-borrow"
        if deadline > state["BorrowDeadline"]:
            return "borrow-budget"
        if op=="permit":
            if state["Intent"] or proof != state["Borrow"]:
                return "permit-binding"
            state.update(Intent=r["Tx"],PermitDeadline=deadline)
            return "permitted"
        if not state["Intent"] or state["Started"] or state["Intent"] != proof:
            return "intent-binding"
        if deadline>state["PermitDeadline"]:
            return "permit-budget"
        state["Started"] = True
        return "dispatched"
    if op=="stop":
        if state["Closed"]:
            return "stopped"
        state["Closed"] = True
        return "closed"
    if op=="resolve":
        needed = "/terminal/drained/absent" if state["Started"] else "/non-start"
        if not state["Intent"] or proof != state["Intent"]+needed:
            return "unsettled"
        state.update(Started=False,Intent="",PermitDeadline=0)
        return "resolved"
    if op=="return":
        if state["Intent"]:
            return "intent-open"
        if not proof or state["Borrow"]!=proof:
            return "borrow-binding"
        state.update(Borrow="",BorrowDeadline=0)
        return "returned"
    if op=="release":
        if not state["Closed"] or state["Intent"] or state["Borrow"] or proof!="isolated":
            return "unsettled"
        state.update(Holder="",Root="",Purpose="",Plan="",Producer="",Grant=0,Deadline=0,Closed=False,Settled=True)
        return "released"
    return "operation"


def close_basis(view, decisions):
    """Evidence a close witness binds: the journal, earlier witnesses and the
    receipts of decisions already journaled. External facts are excluded, so
    a later change to them cannot alter a verified release."""
    return dict(Close=view["Close"], Enrollment=view["Enrollment"], Media=view["Media"],
                Receipts=[r for r in view["Receipts"] if r["Tx"] in decisions])


@dataclass
class Prefix:
    head: str = ""
    state: dict = field(default_factory=empty)
    decisions: dict = field(default_factory=dict)

    def witness(self, view):
        s = self.state
        if not s["Closed"] or s["Intent"] or s["Borrow"] or not s["Holder"]:
            return ""
        return digest(f"close/{self.head}/{s['Grant']}/{sha(close_basis(view, self.decisions))}")


def proposal(bind, parent, prefix, r, veto, witness):
    n = len(prefix.decisions)+1
    state = prefix.state.copy()
    for name in ("Queue","Tasks"):
        state[name] = state[name].copy()
    reason = admit(state,r,n,veto)
    h = dict(Bind=bind, Generation=n, Obligations=sha(state), Previous=prefix.head,
             Reason=reason, Request=r, Version=1, Veto=veto, Witness=witness)
    prepare = dict(Bind=bind,Head=sha(h),Kind="P",Next=n,Obligations=sha(state),
                   Op=r["Op"],Owner=r["Owner"],Parent=digest(parent),Previous=prefix.head,
                   Prior=n-1,Reason=reason,Request=sha(r),Tx=r["Tx"],Version=1,Witness=witness)
    commit = dict(prepare,Kind="C",Parent=sha(prepare))
    return [canonical(obj) for obj in (prepare,h,commit)], state, reason


def receipt_issue(item, granted):
    fields(item, "Delivered Issued Tx")
    issued = item["Delivered"] and granted
    if type(item["Delivered"]) is not bool or item["Issued"] is not issued:
        return "issuance"
    return ""


def local_refusal(view, prefix, request):
    """Check the rights needed to submit a request, even one that would fail."""
    if request["Tx"] in prefix.decisions:
        return "duplicate-transaction"
    op = request["Op"]
    if op not in ("borrow", "permit", "start", "release"):
        return ""

    state = prefix.state
    if not state["Grant"]:
        return "no-delivery"
    grant = parse(view["Media"]["History"][state["Grant"]])["Request"]["Tx"]
    needed = [(grant, "no-delivery")]
    if op in ("permit", "start") and state["Borrow"]:
        needed.append((state["Borrow"], "borrow-undelivered"))
    if op == "start" and state["Intent"]:
        needed.append((state["Intent"], "permit-undelivered"))

    for tx, missing in needed:
        delivered = False
        found = False
        for item in view["Receipts"]:
            if item["Tx"] != tx:
                continue
            if found:
                return "foreign-or-repeated-receipt"
            issue = receipt_issue(item, prefix.decisions[tx] == "granted")
            if issue:
                return issue
            found, delivered = True, item["Delivered"]
        if not delivered:
            return missing
    return ""


def walk(view, prefix):
    media, bind = view["Media"], view["Enrollment"]
    anchor, history = media["Anchor"], media["History"]
    require(anchor and history, "empty-store")
    require(history[0] == anchor[0] == canonical(bind), "genesis")
    prefix.head = sha(bind)
    for i in range(1, min(len(history), (len(anchor)+1)//2)):
        try:
            h = parse(history[i])
            fields(h,"Bind Generation Obligations Previous Reason Request Version Veto Witness")
            validate_request(h["Request"])
            require(h["Version"]==1, "version")
        except Invalid as exc:
            raise Invalid("history-record") from exc
        tx = h["Request"]["Tx"]
        refusal = local_refusal(view, prefix, h["Request"])
        # Repeated IDs precede link diagnostics. Rights apply only to a linked request.
        require(refusal != "duplicate-transaction", refusal)
        require(h["Generation"]==i and h["Previous"]==prefix.head and h["Bind"]==bind,"history-link")
        require(not refusal, refusal)
        raw, state, reason = proposal(bind,anchor[2*i-2],prefix,h["Request"],h["Veto"],h["Witness"])
        require(history[i]==raw[1],"decision")
        require(anchor[2*i-1:2*i+1]==[raw[0],raw[2]],"anchor-link")
        if reason=="released":
            require(h["Witness"] and h["Witness"] in view["Close"],"close-witness")
            earlier = dict(Close=view["Close"][:view["Close"].index(h["Witness"])], Enrollment=bind,
                           Media=dict(History=history[:i],Anchor=anchor[:2*i-1],Residue=[]),
                           Receipts=view["Receipts"])
            require(h["Witness"]==prefix.witness(earlier),"close-witness")
        else:
            require(not h["Witness"],"unexpected-witness")
        prefix.head = digest(raw[1])
        prefix.state = state
        prefix.decisions[tx] = reason
    require(not media["Residue"],"debris")
    require(len(anchor)%2,"pending")
    require(len(anchor)<=2*len(history)-1,"anchor-ahead")
    require(len(anchor)>=2*len(history)-1,"history-ahead")


def inspect(view):
    prefix = Prefix()
    reason = ""
    try:
        walk(view, prefix)
    except Invalid as exc:
        reason = str(exc)
    facts, bind = view["External"], view["Enrollment"]
    for failed, refusal in [
            (facts["Access"]!="ok","anchor-"+facts["Access"]),
            (facts["Bind"]["Incarnation"]!=bind["Incarnation"],"incarnation"),
            (facts["Bind"]!=bind,"binding"),(not facts["Clearance"],"clearance"),
            (facts["Exclusions"]!=EXCLUSIONS,"exclusions"),
            (facts["Historical"]!="unconfirmed","historical-settlement"),
            (not facts["Originals"],"missing-original"), (facts["Restore"],"known-restore"),
            (facts["Intent"],"surviving-intent"), (reason,reason),
            (facts["LostOwner"],"owner-lost"),
            (facts["Receipt"] and facts["Receipt"] not in prefix.decisions,"missing-decision")]:
        if failed:
            return prefix,refusal
    # Inconsistent receipts are a refusal, never a reader failure, so the
    # live verifier answers instead of terminating.
    seen = set()
    for receipt in view["Receipts"]:
        fields(receipt,"Delivered Issued Tx")
        tx = receipt["Tx"]
        if tx not in prefix.decisions or tx in seen:
            return prefix,"foreign-or-repeated-receipt"
        issue = receipt_issue(receipt, prefix.decisions[tx]=="granted")
        if issue:
            return prefix, issue
        seen.add(tx)
    return prefix,""

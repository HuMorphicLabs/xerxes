from ..common.schemas import Tool

ALLOWED = {
    "odin": ["status", "people"],
    "kratos": ["status", "skills", "preview"],
    "echo": ["status"],
    "vesper": ["status", "speak"],
    "eblis": ["status"],
}


def plan(text: str) -> list[Tool]:
    q = text.lower().strip().rstrip("?.")
    if q == "check all cognitive systems":
        return [Tool(subsystem=s, capability="status") for s in ALLOWED]
    if q == "list registered people":
        return [Tool(subsystem="odin", capability="people")]
    if q == "list kratos skills":
        return [Tool(subsystem="kratos", capability="skills")]
    for name in ALLOWED:
        if q in ("check " + name, "show " + name + " status", name + " status"):
            return [Tool(subsystem=name, capability="status")]
    for prefix, s, cap in [
        ("ask vesper to say ", "vesper", "speak"),
        ("preview ", "kratos", "preview"),
    ]:
        if q.startswith(prefix):
            return [Tool(subsystem=s, capability=cap, argument=text[len(prefix) :].strip())]
    raise ValueError("Unsupported command. Try Check all cognitive systems")

def I(name, type="str", desc="", req=True, default=None, choices=None, item_schema=None, role=None):
    return dict(
        name=name,
        type=type,
        description=desc,
        required=req,
        default=default,
        choices=tuple(choices) if choices else None,
        item_schema=item_schema,
        role=role,
    )


def G(name, desc, from_input=None, hint="", connector=None, connector_params=None):
    return dict(name=name, kind="gather", description=desc, from_input=from_input, source_hint=hint,
                connector=connector, connector_params=connector_params or {})


def L(name, desc, prompt, json=False, system="", schema=None, requires=None):
    return dict(
        name=name,
        kind="llm",
        description=desc,
        prompt=prompt.strip("\n"),
        system=system,
        params={"json": True} if json else {},
        schema=schema,
        requires=requires or [],
    )


def A(name, desc, analyzer, **params):
    return dict(name=name, kind="analyze", description=desc, analyzer=analyzer, params=params)


def C(id, check, desc, blocking=True, **params):
    return dict(id=id, check=check, description=desc, blocking=blocking, params=params)


JUR = I(
    "jurisdiction",
    "str",
    "Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks.",
    False,
    "CA",
    ["CA", "US", "EU", "OTHER"],
)
NFA = C(
    "not-financial-advice",
    "notice",
    "Research aid only, not financial or investment advice.",
    False,
)
CASL = lambda field: C(
    "casl-consent",
    "consent_required",
    "Commercial electronic messages to Canadians need express or implied consent (CASL); "
    "GDPR needs a lawful basis. Only opted-in or existing-relationship contacts may be messaged. "
    "Every message must identify you and include a working unsubscribe.",
    field=field,
    consent_key="consent",
    allowed=("express", "implied"),
)

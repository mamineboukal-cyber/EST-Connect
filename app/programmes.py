from fastapi import APIRouter

router = APIRouter(prefix="/api/programmes", tags=["programmes"])

# The programmes (filières) of the DUT at EST Tétouan.
# This is the ONLY place to change: add, remove or rename a line here.
PROGRAMMES = [
    {"code": "GI", "name": "Génie Informatique"},
    {"code": "IA", "name": "Intelligence Artificielle"},
    {"code": "GE", "name": "Génie Électrique"},
    {"code": "GM", "name": "Génie Mécanique"},
    {"code": "GC", "name": "Génie Civil"},
    {"code": "TM", "name": "Techniques de Management"},
]


# True if code is one of the programmes above (for example "GI").
def is_valid_programme(code):
    for programme in PROGRAMMES:
        if programme["code"] == code:
            return True
    return False


# The list of programmes, used to fill the dropdowns in the pages.
@router.get("")
def list_programmes():
    return PROGRAMMES

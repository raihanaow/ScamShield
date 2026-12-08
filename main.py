import os
from app_gui import AplikasiScamShield
from scamshield import ScamShieldEngine


def main() -> None:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    engine = ScamShieldEngine()
    app = AplikasiScamShield(engine)
    app.mainloop()


if __name__ == "__main__":
    main()
"""Exception khusus ScamShield (hierarki exception)."""


class ScamShieldError(Exception):
    """Induk semua error di aplikasi ini."""


class PesanKosongError(ScamShieldError):
    pass


class DomainTidakValidError(ScamShieldError):
    pass


class DatasetError(ScamShieldError):
    pass


class BerkasError(ScamShieldError):
    pass


class ModelBelumDilatihError(ScamShieldError):
    pass


class NomorTidakValidError(ScamShieldError):
    pass


class SumberTidakTersediaError(ScamShieldError):
    """Sumber data eksternal (API) tidak bisa dihubungi atau balasannya tidak sesuai."""


class ModelTidakTersediaError(ScamShieldError):
    """Model siap pakai (Hugging Face) belum terpasang atau gagal dimuat."""

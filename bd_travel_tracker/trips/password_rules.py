"""One easy password rule: a minimum length. Nothing else gets in the way."""

from django.core.exceptions import ValidationError

MIN_PASSWORD_LENGTH = 6
BANGLA_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


class SimplePasswordValidator:
    """Only asks for a few characters. A password like the username is allowed."""

    def __init__(self, min_length=MIN_PASSWORD_LENGTH):
        self.min_length = min_length

    def validate(self, password, user=None):
        if len(password or "") < self.min_length:
            raise ValidationError(
                "Use at least %(n)d characters. / পাসওয়ার্ডে অন্তত %(bn)sটি অক্ষর দিন।",
                code="password_too_short",
                params={"n": self.min_length, "bn": str(self.min_length).translate(BANGLA_DIGITS)},
            )

    def get_help_text(self):
        return f"At least {self.min_length} characters. / অন্তত {str(self.min_length).translate(BANGLA_DIGITS)}টি অক্ষর।"

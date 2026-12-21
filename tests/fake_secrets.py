import base64
import random
import string

LETTERS_AND_DIGITS = string.ascii_letters + string.digits
generator = random.Random(20)


def random_text(length, alphabet=LETTERS_AND_DIGITS):
    return "".join(generator.choices(alphabet, k=length))


def discord_bot_token():
    user_id = base64.urlsafe_b64encode(random_text(18, "123456789").encode()).decode()
    return ".".join([user_id, random_text(6), random_text(38)])


def discord_webhook():
    return "/".join(
        ["https://discord.com/api", "webhooks", random_text(18, "123456789"), random_text(68)]
    )


def stripe_key(mode):
    return "_".join(["sk", mode, random_text(24)])


def github_token():
    return "_".join(["ghp", random_text(36)])


def github_fine_grained_token():
    return "_".join(["github", "pat", random_text(22), random_text(59)])


def aws_access_key():
    return "AK" + "IA" + random_text(16, string.ascii_uppercase + "234567")


def aws_secret_key():
    return "a1B2" + random_text(36)


def google_api_key():
    return "AI" + "za" + random_text(35)


def private_key(kind="RSA "):
    lines = [random_text(64) for _ in range(4)]
    dashes = "-" * 5
    header = f"{dashes}BEGIN {kind}PRIVATE KEY{dashes}"
    return "\n".join([header, *lines, header.replace("BEGIN", "END")])


def password():
    return "a7" + random_text(18)

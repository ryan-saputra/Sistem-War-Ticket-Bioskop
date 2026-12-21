import re

from app.interfaces.ai_evaluator import IAIEvaluator
from app.schemas.grading import GradingSummary


ASPECT_KEYWORDS = {
    "cerita", "alur", "akting", "pemeran", "visual", "sinematografi",
    "audio", "musik", "soundtrack", "suara", "gambar", "efek", "ending",
    "karakter", "dialog", "durasi", "sutradara", "bioskop", "studio",
}

POSITIVE_KEYWORDS = {
    "bagus", "baik", "seru", "keren", "menarik", "mantap", "puas",
    "memukau", "rekomendasi", "recommended", "wajib", "lucu", "tegang",
    "hebat", "sempurna", "menyenangkan", "suka", "indah", "luar biasa",
}

NEGATIVE_KEYWORDS = {
    "buruk", "jelek", "kecewa", "membosankan", "lambat", "kurang",
    "gagal", "payah", "mengerikan", "mengecewakan", "membingungkan",
    "hambar", "bosan", "tidak menarik", "tidak bagus",
}

NEGATIONS = {"tidak", "tak", "bukan", "kurang", "belum", "gak", "nggak", "enggak"}


def _sentiment_counts(tokens: list[str]) -> tuple[int, int]:
    positive = 0
    negative = 0
    for index, token in enumerate(tokens):
        window = tokens[max(0, index - 3):index]
        negated = any(item in NEGATIONS for item in window)
        if token in POSITIVE_KEYWORDS:
            if negated:
                negative += 1
            else:
                positive += 1
        elif token in NEGATIVE_KEYWORDS:
            if negated and token not in {"kurang"}:
                positive += 1
            else:
                negative += 1
    return positive, negative


class ReviewFeedbackEvaluator(IAIEvaluator):
    """Evaluator lokal untuk kualitas ulasan dan konsistensi rating film."""

    def evaluate(
        self,
        answer: str,
        reference: str,
        rating: int | None = None
    ) -> GradingSummary:
        if not answer.strip():
            raise ValueError("Ulasan tidak boleh kosong")
        if not reference.strip():
            raise ValueError("Referensi film tidak boleh kosong")
        if rating is not None and rating not in range(1, 6):
            raise ValueError("Rating harus berada pada rentang 1 sampai 5")

        tokens = re.findall(r"[a-zA-Z0-9]+", answer.lower())
        word_set = set(tokens)
        ref_tokens = set(re.findall(r"[a-zA-Z0-9]+", reference.lower()))
        word_count = len(tokens)

        # Panjang hanya salah satu indikator, bukan penentu dominan.
        length_ratio = min(word_count / 18, 1.0)
        length_score = length_ratio * 0.35

        aspect_hits = word_set & ASPECT_KEYWORDS
        aspect_score = min(len(aspect_hits) / 3, 1.0) * 0.25

        positive_count, negative_count = _sentiment_counts(tokens)
        sentiment_total = positive_count + negative_count
        sentiment_score = min(sentiment_total / 2, 1.0) * 0.15

        context_hits = word_set & ref_tokens
        context_score = min(len(context_hits) / 2, 1.0) * 0.05

        if sentiment_total == 0:
            sentiment_label = "netral atau belum cukup bukti"
        elif positive_count > negative_count:
            sentiment_label = "positif"
        elif negative_count > positive_count:
            sentiment_label = "negatif"
        else:
            sentiment_label = "campuran"

        consistency_label = "belum dapat dinilai"
        consistency_score = 0.5
        if rating is not None and sentiment_total:
            if rating >= 4:
                expected = "positive"
            elif rating <= 2:
                expected = "negative"
            else:
                expected = "mixed"
            if expected == "positive":
                aligned = positive_count > negative_count
            elif expected == "negative":
                aligned = negative_count > positive_count
            else:
                # Rating tengah menerima sentimen seimbang/campuran.
                aligned = positive_count > 0 and negative_count > 0 or positive_count == negative_count
            consistency_score = 1.0 if aligned else 0.0
            consistency_label = "sesuai" if aligned else "perlu dikonfirmasi"

        score = round(
            min(
                length_score
                + aspect_score
                + sentiment_score
                + context_score
                + consistency_score * 0.20,
                1.0
            ),
            2
        )

        if score >= 0.80:
            grade, quality = "A", "Sangat informatif"
        elif score >= 0.60:
            grade, quality = "B", "Informatif"
        elif score >= 0.40:
            grade, quality = "C", "Cukup jelas"
        else:
            grade, quality = "D", "Perlu dilengkapi"

        details = [
            f"{quality} ({word_count} kata).",
            f"Sentimen komentar: {sentiment_label}.",
        ]
        if rating is not None:
            details.append(f"Konsistensi rating {rating}/5: {consistency_label}.")
            if consistency_label == "perlu dikonfirmasi":
                details.append(
                    "Isi komentar tampak tidak sejalan dengan rating. "
                    "Mohon periksa kembali pilihan bintang; sistem tidak mengubah rating otomatis."
                )
        if aspect_hits:
            details.append(f"Aspek film: {', '.join(sorted(aspect_hits)[:5])}.")
        else:
            details.append("Saran: bahas aspek alur, akting, visual, atau audio.")
        if word_count < 8:
            details.append("Saran: tambahkan alasan atau contoh pengalaman menonton.")

        return GradingSummary(
            grade=grade,
            similarity_score=score,
            notes=" ".join(details)
        )

class PolitiqueContenuMiddleware:
    """N'autorise que les scripts et styles servis par le site."""

    POLITIQUE = (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        reponse = self.get_response(request)
        if not request.path.startswith("/admin/"):
            reponse.setdefault("Content-Security-Policy", self.POLITIQUE)
        return reponse

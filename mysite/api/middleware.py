class UserRoleMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        print(f"=== DEBUG Middleware ===")
        print(f"Path: {request.path}")
        print(f"Headers: {dict(request.headers)}")
        print(f"Session: user_id={request.session.get('user_id')}, user_type={request.session.get('user_type')}")
        
        # Для веб-запросов берем из сессии
        if 'user_id' in request.session:
            request.user_id = request.session.get('user_id')
            request.user_type = request.session.get('user_type', 'user')
        # Для API запросов берем из заголовков
        else:
            request.user_id = request.headers.get('X-User-Id')
            request.user_type = request.headers.get('X-User-Type', 'user')
        
        response = self.get_response(request)
        return response
def pagination_context(request):
    """Добавляет контекстные переменные для пагинации"""
    def get_page_range(current_page, total_pages, delta=2):
        """Генерирует диапазон страниц для отображения"""
        range_list = []
        for i in range(1, total_pages + 1):
            if i == 1 or i == total_pages or (i >= current_page - delta and i <= current_page + delta):
                range_list.append(i)
            elif range_list and range_list[-1] != '...':
                range_list.append('...')
        return range_list
    
    return {
        'get_page_range': get_page_range
    }
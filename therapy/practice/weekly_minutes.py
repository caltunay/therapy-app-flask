from datetime import datetime, timedelta

DAY_NAMES = ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz']


def last_seven_days(analytics_data, today=None):
    """Turn session records into the last 7 days, oldest first and ending today.

    A day without a record gets 0 minutes.
    """
    today = today or datetime.now()
    minutes = {record['day']: int(record['total_session_time_minutes'] or 0)
               for record in analytics_data}
    days = [today - timedelta(days=ago) for ago in range(6, -1, -1)]
    return [{
        'name': 'Bugün' if day == today else DAY_NAMES[day.weekday()],
        'minutes': minutes.get(day.strftime('%d-%m-%Y'), 0),
    } for day in days]

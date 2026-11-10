import os
from datetime import datetime

class SaveLogs:

    @staticmethod
    def save(message: str):

        folder = os.path.join(os.getcwd(), "home")

        os.makedirs(folder, exist_ok=True)

        path = os.path.join(folder, "logs.txt")

        with open(path, "a", encoding="utf-8") as log:
            log.write(f"\n{SaveLogs._instant()}|{message}" + "\n")

    @staticmethod
    def _instant() -> str:
        date_time = datetime.now()

        day = date_time.day
        month = date_time.month
        year = date_time.year
        hour = date_time.hour
        minute = date_time.minute
        second = date_time.second

        return f"{day}/{month}/{year} {hour}:{minute}:{second}"

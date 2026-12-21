"""Единый формат дат DD/MM/YYYY по требованию задания (в т.ч. в Django Admin)."""
DATE_FORMAT = 'd/m/Y'
DATETIME_FORMAT = 'd/m/Y H:i'
SHORT_DATE_FORMAT = 'd/m/Y'
SHORT_DATETIME_FORMAT = 'd/m/Y H:i'
TIME_FORMAT = 'H:i'
DATE_INPUT_FORMATS = ['%d/%m/%Y', '%Y-%m-%d']

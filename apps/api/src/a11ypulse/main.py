from a11ypulse.config.settings import get_settings
from a11ypulse.presentation.app import create_app

app = create_app(get_settings())

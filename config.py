from dataclasses import dataclass , field


@dataclass
class Config:

    model : str = "you_model"
    host : str = "ip address (eg 192.168.1.4)"
    database : str = "the name of the database"
    user : str = "username "
    password : str = "passwords"
    port : int = 1433

    schema_path : str = "forvanaai.sql"

    # Correct annotation and value
    max_tool_iterations: int = 30
    model_temperature : float = 0.1
    model_streaming : bool = True
    # Use default_factory for mutable defaults
    access_group: list[str] = field(default_factory=lambda: ['admin', 'user'])


    id : str = "user"

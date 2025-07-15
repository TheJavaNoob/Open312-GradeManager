from os import name
from flask import Flask, render_template, render_template_string
from datetime import datetime, date, time
from decimal import Decimal
from dataclasses import dataclass
from enum import Enum
import json

from pydantic import BaseModel

app = Flask(__name__)

class TestEnum(Enum):
    VALUE1 = "test1"
    VALUE2 = "test2"

@dataclass
class TestDataclass:
    name: str
    value: int

class TestClass:
    def __init__(self, name, value):
        self.name = name
        self.value = value

class TestBaseModel(BaseModel):
    name: str
    value: int
    def __json__(self):
        return self.model_dump_json()

@app.route('/test-json')
def test_json_serialization():
    # Test various data types
    # test_data = {
    #     'string': 'Hello World',
    #     'integer': 42,
    #     'float': 3.14,
    #     'boolean': True,
    #     'none': None,
    #     'list': [1, 2, 3, 'hello'],
    #     'dict': {'key': 'value', 'number': 123},
    #     'nested_dict': {'level1': {'level2': {'value': 'deep'}}},
    #     'datetime': datetime.now(),
    #     'date': date.today(),
    #     'time': time(14, 30, 45),
    #     'decimal': Decimal('10.50'),
    #     'enum': TestEnum.VALUE1,
    #     'dataclass': TestDataclass('test', 100),
    #     'custom_class': TestClass('test', 200),
    #     'set': {1, 2, 3},
    #     'tuple': (1, 2, 3),
    #     'bytes': b'hello',
    #     'complex': complex(1, 2),
    # }
    test_data = TestBaseModel(name='example', value=123)
    test_dict = {
        "name": "example",
        "value": 123,
    }
    return render_template("json_test.html", test_data=test_data.model_dump_json())

if __name__ == '__main__':
    app.run(debug=True, port=5001)

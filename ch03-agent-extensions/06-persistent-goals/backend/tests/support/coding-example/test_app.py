import unittest
from app import greeting

class GreetingTests(unittest.TestCase):
    def test_name(self):
        self.assertEqual(greeting('Ada'), 'Hello, Ada')
    def test_whitespace(self):
        self.assertEqual(greeting(' Ada '), 'Hello, Ada')
    def test_empty(self):
        self.assertEqual(greeting(''), 'Hello, world')
    def test_blank(self):
        self.assertEqual(greeting('   '), 'Hello, world')

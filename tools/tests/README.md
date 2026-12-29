# Offline protocol tests

Run from the repository root:

~~~sh
python3 -m unittest discover -s tools/tests -v
~~~

These tests validate packet builders and parsers against public, documented wire vectors. They do not access the sensor and do not establish hardware compatibility.

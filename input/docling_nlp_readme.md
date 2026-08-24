# Graph Language Models

[![PyPI version](https://img.shields.io/pypi/v/docling-nlp)](https://pypi.org/project/docling-nlp/)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/docling-nlp)](https://pypi.org/project/docling-nlp/)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![Pybind11](https://img.shields.io/badge/build-pybind11-blue)](https://github.com/pybind/pybind11/)
[![Platforms](https://img.shields.io/badge/platform-macos%20|%20linux%20|%20windows-blue)](https://github.com/docling-project/docling-nlp/)
[![License MIT](https://img.shields.io/github/license/docling-project/docling-nlp)](https://opensource.org/licenses/MIT)

## Getting Started

### Finding entities and relations via NLP on text and documents

To get easily started, simply install the `docling-nlp` package from PyPi. This can be
done using the traditional `pip install docling-nlp` or via uv `uv add docling-nlp`.

Below, you can find the code-snippet to process pieces of text,

```python
from docling_nlp.utils.load_pretrained_models import load_pretrained_nlp_models
from docling_nlp.nlp_utils import init_nlp_model, print_on_shell

load_pretrained_nlp_models(force=False, verbose=False)
mdl = init_nlp_model()
```

The last command will print the pandas dataframes on the shell and provides the following output.
The NLP can also be applied on entire documents represented as JSON.

### Creating Graphs from NLP entities and relations in document collections

To create graphs, you need two ingredients, namely,

1. a collection of text or documents
2. a set of NLP models that provide entities and relations

Below is a code snippet to create the graph using these basic ingredients,

```python
odir = "<ouput-dir-to-save-graph>"
json_files = ["json-file of converted PDF document"]
model_names = "<list of NLP models:langauge;term;verb;abbreviation>"

glm = create_glm_from_docs(odir, json_files, model_names)
```

## Install for development

### Python installation

To use the python interface, first make sure all dependencies are installed. We use uv for that.
To install all the dependent python packages and get the python bindings, simply execute the uv sync command.

### CXX compilation

To compile the C++ code from scratch, simply run the cmake command in the docling-nlp root folder to create the build directory.
Next, compile the code from scratch using cmake build with parallel jobs.

## Run using the Python Interface

### NLP and GLM examples

To run the examples, execute the scripts using uv run python. Examples are,

1. **apply NLP on document(s)**: Run the nlp_apply_on_docs script with json path and language;term models.
2. **analyse NLP on document(s)**: Run the analysis script with the generated nlp json files.
3. **create GLM from document(s)**: Run the glm_create_from_docs script with your json document path.

## Run using CXX executables

If you like to be bare-bones, you can also use the executables for NLP and GLM directly.
In general, we follow a simple scheme using modes and JSON configuration files.
In both cases, the modes can be queried directly via the help flag.
The configuration files can be generated using the create-configs mode.

### Natural Language Processing (NLP)

After you have generated the configuration files you can train simple NLP models using the train mode,
or leverage pre-trained models using the predict mode with the appropriate configuration files.

### Graph Language Models (GLM)

You can create a GLM using the create mode with the glm configuration file,
or explore interactively the GLM using the explore mode.

## Testing

To run the tests, simply execute the pytest command after installation using uv run pytest with the tests directory.

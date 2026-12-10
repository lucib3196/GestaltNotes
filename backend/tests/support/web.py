def dependency_calls(dependant):
    calls = {dependant.call}
    for child in dependant.dependencies:
        calls.update(dependency_calls(child))
    return calls

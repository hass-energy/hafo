import { afterAll } from "vitest";

import { stopElementRetries } from "./register-element";

// jsdom has no layout, so it does not implement this browser API
Element.prototype.scrollIntoView = () => undefined;

// Loading the entry module starts intervals that keep its elements registered for a while.
// They are cancelled when each test file ends, so they cannot fire into the next file's environment.
afterAll(stopElementRetries);

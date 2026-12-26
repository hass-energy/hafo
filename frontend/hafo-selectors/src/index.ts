import { EquationsField } from "./EquationsField";
import { InputsField } from "./InputsField";
import { defineSelector } from "./selector-element";

// Home Assistant renders a selector of type X as the element `ha-selector-X`
defineSelector("hafo_equations", EquationsField);
defineSelector("hafo_inputs", InputsField);

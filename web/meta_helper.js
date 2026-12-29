/**
 * ================================================================================
 * Module Name   : Metadata Helper UI Extension (ADN)
 * Author        : ADN
 * Version       : 1.3.0
 * Date          : December 2026
 * Environment   : ComfyUI (Frontend Web Extension)
 * Dependencies  : ../../scripts/app.js
 *
 * Description :
 *     ComfyUI frontend extension for the "Metadata Helper (ADN)" node.
 *     Manages dynamic addition ("Add metadata") and individual removal ("X")
 *     for up to 10 optional key-value metadata pairs.
 *
 * Target Nodes :
 *     - ADN_Image_Metadata_Helper_Node (Metadata Helper (ADN))
 * ================================================================================
 */

import { app } from "../../scripts/app.js";

const MAX_EXTRA = 10;

function setWidgetVisibility(widget, visible) {
    if (!widget) return;
    if (!widget._origType) {
        widget._origType = widget.type;
        widget._origComputeSize = widget.computeSize;
    }
    if (visible) {
        widget.type = widget._origType;
        widget.computeSize = widget._origComputeSize;
        widget.hidden = false;
    } else {
        widget.type = "hidden";
        widget.computeSize = () => [0, -4];
        widget.hidden = true;
    }
}

function updateExtraWidgets(node) {
    const count = node._adnVisibleExtraCount || 0;
    for (let i = 1; i <= MAX_EXTRA; i++) {
        const kw = node.widgets?.find((w) => w.name === `extra_key_${i}`);
        const vw = node.widgets?.find((w) => w.name === `extra_value_${i}`);
        const rw = node._adnRemoveBtns?.[i - 1];
        const show = i <= count;
        setWidgetVisibility(kw, show);
        setWidgetVisibility(vw, show);
        setWidgetVisibility(rw, show);
    }
    if (node._adnAddBtn) {
        node._adnAddBtn.name = count >= MAX_EXTRA ? `Add metadata (Max ${MAX_EXTRA})` : `Add metadata (${count}/${MAX_EXTRA})`;
    }
    node.setSize([node.size[0], node.computeSize()[1]]);
    app.graph?.setDirtyCanvas(true, true);
}

function removeExtraPair(node, index) {
    const count = node._adnVisibleExtraCount || 0;
    if (index < 1 || index > count) return;

    // Shift subsequent pairs up so no gap remains
    for (let i = index; i < count; i++) {
        const currK = node.widgets?.find((w) => w.name === `extra_key_${i}`);
        const currV = node.widgets?.find((w) => w.name === `extra_value_${i}`);
        const nextK = node.widgets?.find((w) => w.name === `extra_key_${i + 1}`);
        const nextV = node.widgets?.find((w) => w.name === `extra_value_${i + 1}`);
        if (currK && nextK) currK.value = nextK.value;
        if (currV && nextV) currV.value = nextV.value;
    }

    // Clear the last active pair
    const lastK = node.widgets?.find((w) => w.name === `extra_key_${count}`);
    const lastV = node.widgets?.find((w) => w.name === `extra_value_${count}`);
    if (lastK) lastK.value = "";
    if (lastV) lastV.value = "";

    node._adnVisibleExtraCount = Math.max(0, count - 1);
    updateExtraWidgets(node);
}

/**
 * Remove auto-generated convertible input sockets for internal widgets so only
 * explicit connections (metadata_json, image) remain on the node.
 */
function stripWidgetInputSockets(node) {
    if (!node.inputs) return;
    const allowedInputs = new Set(["metadata_json", "image"]);
    for (let i = node.inputs.length - 1; i >= 0; i--) {
        if (!allowedInputs.has(node.inputs[i].name)) {
            node.removeInput(i);
        }
    }
}

/**
 * Initialize dynamic UI controls ("X Remove #i" placed right below each key/value
 * pair and "Add metadata" at the bottom) without shifting widget serialization
 * indices or altering input socket slots.
 */
function setupMetadataHelperNode(node) {
    if (node._adnHelperInitialized) return;
    node._adnHelperInitialized = true;

    // Strip hidden convertible sockets from extra_key/extra_value widgets
    stripWidgetInputSockets(node);

    node._adnRemoveBtns = [];

    // Insert non-serialized remove buttons right after each extra_value_i widget
    for (let i = 1; i <= MAX_EXTRA; i++) {
        const valIdx = node.widgets.findIndex((w) => w.name === `extra_value_${i}`);
        const btn = node.addWidget(
            "button",
            `X Remove #${i}`,
            null,
            () => {
                removeExtraPair(node, i);
            },
            { serialize: false }
        );
        btn.serialize = false;
        if (valIdx !== -1) {
            node.widgets.pop();
            node.widgets.splice(valIdx + 1, 0, btn);
        }
        node._adnRemoveBtns.push(btn);
    }

    // Add "Add metadata" button at the bottom
    node._adnAddBtn = node.addWidget(
        "button",
        `Add metadata (0/${MAX_EXTRA})`,
        null,
        () => {
            if (node._adnVisibleExtraCount < MAX_EXTRA) {
                node._adnVisibleExtraCount += 1;
                updateExtraWidgets(node);
            }
        },
        { serialize: false }
    );
    node._adnAddBtn.serialize = false;

    // Detect already-populated pairs (when loading saved workflows)
    let initialCount = 0;
    for (let i = 1; i <= MAX_EXTRA; i++) {
        const kw = node.widgets?.find((w) => w.name === `extra_key_${i}`);
        const vw = node.widgets?.find((w) => w.name === `extra_value_${i}`);
        if ((kw && kw.value) || (vw && vw.value)) {
            initialCount = i;
        }
    }
    
    
    node._adnVisibleExtraCount = initialCount;
    updateExtraWidgets(node);
}
app.registerExtension({
    name: "ADN.MetadataHelper",
    nodeCreated(node) {
        if (node.comfyClass === "ADN_Image_Metadata_Helper_Node") {
            setupMetadataHelperNode(node);

            const origOnConfigure = node.onConfigure;
            node.onConfigure = function () {
                const res = origOnConfigure ? origOnConfigure.apply(this, arguments) : undefined;
                let count = 0;
                for (let i = 1; i <= MAX_EXTRA; i++) {
                    const kw = this.widgets?.find((w) => w.name === `extra_key_${i}`);
                    const vw = this.widgets?.find((w) => w.name === `extra_value_${i}`);
                    if ((kw && kw.value) || (vw && vw.value)) {
                        count = i;
                    }
                }
                this._adnVisibleExtraCount = count;
                updateExtraWidgets(this);
                return res;
            };
        }
    },
});

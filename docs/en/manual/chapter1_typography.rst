.. _sec-typography:

Typography, Admonitions & Cross-References Stress Test
======================================================

This chapter verifies: four-level heading hierarchy, all 8 admonition boxes, deeply nested lists, cross-chapter references, external links with footnotes, and math formulas with electrical symbols.

Section Example
---------------

Body text uses modern sans-serif font stack with paragraph spacing and line height optimized for long-form technical reading. When referencing `Sphinx official documentation <https://www.sphinx-doc.org/>`_, web readers can click to jump directly, while PDF output automatically converts links to page-bottom footnotes for print readers.

Cross-chapter numbered references are also verified: see system block diagram :numref:`fig-arch-diagram`, multi-page register table :numref:`tab-reg-map`, and initialization code listing :numref:`code-init-sample`.

Subsection Example
~~~~~~~~~~~~~~~~~~

Typical electrical operating conditions: operating temperature range -40 °C ~ +85 °C, supply voltage :math:`3.3\,\text{V} \pm 5\%`, typical quiescent current :math:`\le 15\,\mu\text{A}`, pull-up resistor nominal value :math:`45\,\text{k}\Omega`. Note: inline formulas use the ``:math:`` role, ensuring special Greek and mathematical symbols render 100% accurately in both web and PDF output without missing glyphs.

Subsubsection Example
^^^^^^^^^^^^^^^^^^^^^

Fourth-level headings subdivide specific hardware characteristics or register bit-field descriptions, using softer gray tones to avoid competing with higher-level heading weights.

Full 8 Admonition Box Styles
----------------------------

.. note::

   **Note**: Used to supplement technical background or default configuration behavior.

.. tip::

   **Tip**: Enabling ``DMA`` burst transfers can significantly reduce CPU interrupt overhead during high-frequency communication.

.. hint::

   **Hint**: Use ``python build.py pdf --strict`` to automatically catch all broken-link warnings before release.

.. important::

   **Important**: Before modifying the system clock ``PLL`` divider, the clock source must first be switched to the internal high-speed oscillator.

.. warning::

   **Warning**: GPIO pins have a maximum voltage rating of ``3.6V``. Directly connecting ``5V`` signals will cause permanent chip damage.

.. caution::

   **Caution**: Hot-plugging debug interfaces may cause transient surges. Disconnect main power first.

.. danger::

   **Danger**: High-voltage isolation area testing requires insulated protective equipment. Single-person operation is strictly prohibited.

.. error::

   **Error**: If Bootloader verification fails, check whether Flash programming mode is set to ``QIO``.

Deeply Nested List Stress Test (Validating ``maxlistdepth``)
------------------------------------------------------------

1. Level 1: System boot sequence

   * Level 2: ROM stage bootstrap

     1. Level 3: Check boot pin levels
     2. Level 3: Initialize external Flash controller

        * Level 4: Read partition table

          * Level 5: Verify application image SHA-256 digest

            * Level 6: Jump to application entry point ``app_main()``

              * Level 7: Breaking traditional LaTeX depth limits, compiles with zero errors

Math Formulas & Clock Calculations
----------------------------------

The UART fractional baud rate generator formula:

.. math::
   :label: eq-baudrate

   \text{Baudrate} = \frac{f_{\text{APB}}}{\text{DIV}_{\text{int}} + \frac{\text{DIV}_{\text{frac}}}{16}}

Referring to equation :eq:`eq-baudrate`, when :math:`f_{\text{APB}} = 80\,\text{MHz}`, the error can be kept within :math:`0.1\%` by properly configuring the integer and fractional dividers.

Multiple consecutive paragraphs demonstrate paragraph indent behavior. The first paragraph after a heading is flush left in English typography; subsequent paragraphs are indented by 1.5em.

This is the second paragraph. It should be indented to show the visual distinction between paragraphs. In technical documentation, consistent paragraph spacing helps readers navigate dense material.

A third paragraph further confirms the indent pattern. Notice how the indent only applies to body paragraphs, not to list items, table cells, or admonition boxes.

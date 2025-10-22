"""
Excel export functionality for lead data
"""
import os
import logging
from datetime import datetime
from typing import List, Dict
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ExcelExporter:
    """Export lead data to Excel with formatting"""

    def __init__(self, output_dir: str = None):
        """
        Initialize Excel exporter

        Args:
            output_dir: Output directory for Excel files
        """
        self.output_dir = output_dir or config.OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)

    def export_leads(self, leads: List[Dict], filename: str = None, search_params: Dict = None) -> str:
        """
        Export leads to Excel file

        Args:
            leads: List of lead dictionaries
            filename: Output filename (optional)
            search_params: Search parameters used (for metadata)

        Returns:
            Path to created Excel file
        """
        if not leads:
            logger.warning("No leads to export")
            return None

        # Generate filename if not provided
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            keyword = search_params.get('keyword', 'leads') if search_params else 'leads'
            keyword_safe = ''.join(c if c.isalnum() else '_' for c in keyword)
            filename = f"{keyword_safe}_{timestamp}.xlsx"

        filepath = os.path.join(self.output_dir, filename)

        logger.info(f"Exporting {len(leads)} leads to {filepath}")

        # Prepare data for DataFrame
        df_data = []
        for lead in leads:
            row = {
                'Company Name': lead.get('name', ''),
                'Address': lead.get('address', ''),
                'City': lead.get('city', ''),
                'Phone Number': lead.get('phone', ''),
                'Website': lead.get('website', ''),
                'Email': ', '.join(lead.get('emails', [])) if isinstance(lead.get('emails'), list) else lead.get('email', ''),
                'LinkedIn Profile': lead.get('linkedin', ''),
                'Founder Name': lead.get('founder_name', ''),
                'Founder LinkedIn': lead.get('founder_linkedin', ''),
                'Business Type': lead.get('business_type', ''),
                'Rating': lead.get('rating', ''),
                'Reviews Count': lead.get('reviews_count', ''),
                'Additional Info': lead.get('additional_info', ''),
                'Source': lead.get('source', 'Google Places'),
                'Search Keyword': lead.get('search_keyword', ''),
                'Date Found': lead.get('date_found', datetime.now().strftime('%Y-%m-%d'))
            }
            df_data.append(row)

        # Create DataFrame
        df = pd.DataFrame(df_data)

        # Write to Excel
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Leads', index=False)

            # Get workbook and worksheet
            workbook = writer.book
            worksheet = writer.sheets['Leads']

            # Format header
            self._format_header(worksheet)

            # Auto-adjust column widths
            self._auto_adjust_columns(worksheet)

            # Add filters
            worksheet.auto_filter.ref = worksheet.dimensions

            # Add metadata sheet if search params provided
            if search_params:
                self._add_metadata_sheet(workbook, search_params, len(leads))

        logger.info(f"Successfully exported leads to {filepath}")
        return filepath

    def _format_header(self, worksheet):
        """
        Format header row

        Args:
            worksheet: Excel worksheet
        """
        header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
        header_font = Font(bold=True, color='FFFFFF', size=11)

        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')

    def _auto_adjust_columns(self, worksheet):
        """
        Auto-adjust column widths

        Args:
            worksheet: Excel worksheet
        """
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter

            for cell in column:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except:
                    pass

            adjusted_width = min(max_length + 2, 50)  # Cap at 50
            worksheet.column_dimensions[column_letter].width = adjusted_width

    def _add_metadata_sheet(self, workbook, search_params: Dict, total_leads: int):
        """
        Add metadata sheet with search information

        Args:
            workbook: Excel workbook
            search_params: Search parameters
            total_leads: Total number of leads found
        """
        ws = workbook.create_sheet('Search Info')

        # Add search parameters
        ws['A1'] = 'Lead Generation Report'
        ws['A1'].font = Font(bold=True, size=14)

        row = 3
        ws[f'A{row}'] = 'Search Parameters:'
        ws[f'A{row}'].font = Font(bold=True)

        row += 1
        for key, value in search_params.items():
            ws[f'A{row}'] = key.replace('_', ' ').title()
            ws[f'B{row}'] = str(value)
            row += 1

        row += 1
        ws[f'A{row}'] = 'Results:'
        ws[f'A{row}'].font = Font(bold=True)

        row += 1
        ws[f'A{row}'] = 'Total Leads Found'
        ws[f'B{row}'] = total_leads

        row += 1
        ws[f'A{row}'] = 'Date Generated'
        ws[f'B{row}'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Adjust column widths
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 40

    def append_to_existing(self, leads: List[Dict], filepath: str) -> bool:
        """
        Append leads to existing Excel file

        Args:
            leads: List of lead dictionaries
            filepath: Path to existing Excel file

        Returns:
            True if successful, False otherwise
        """
        try:
            # Read existing data
            existing_df = pd.read_excel(filepath, sheet_name='Leads')

            # Prepare new data
            new_data = []
            for lead in leads:
                row = {
                    'Company Name': lead.get('name', ''),
                    'Address': lead.get('address', ''),
                    'City': lead.get('city', ''),
                    'Phone Number': lead.get('phone', ''),
                    'Website': lead.get('website', ''),
                    'Email': ', '.join(lead.get('emails', [])) if isinstance(lead.get('emails'), list) else lead.get('email', ''),
                    'LinkedIn Profile': lead.get('linkedin', ''),
                    'Founder Name': lead.get('founder_name', ''),
                    'Founder LinkedIn': lead.get('founder_linkedin', ''),
                    'Business Type': lead.get('business_type', ''),
                    'Rating': lead.get('rating', ''),
                    'Reviews Count': lead.get('reviews_count', ''),
                    'Additional Info': lead.get('additional_info', ''),
                    'Source': lead.get('source', 'Google Places'),
                    'Search Keyword': lead.get('search_keyword', ''),
                    'Date Found': lead.get('date_found', datetime.now().strftime('%Y-%m-%d'))
                }
                new_data.append(row)

            # Combine data
            new_df = pd.DataFrame(new_data)
            combined_df = pd.concat([existing_df, new_df], ignore_index=True)

            # Remove duplicates based on company name and address
            combined_df = combined_df.drop_duplicates(subset=['Company Name', 'Address'], keep='first')

            # Write back to Excel
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                combined_df.to_excel(writer, sheet_name='Leads', index=False)
                worksheet = writer.sheets['Leads']
                self._format_header(worksheet)
                self._auto_adjust_columns(worksheet)
                worksheet.auto_filter.ref = worksheet.dimensions

            logger.info(f"Successfully appended {len(new_data)} leads to {filepath}")
            return True

        except Exception as e:
            logger.error(f"Error appending to Excel file: {str(e)}")
            return False

import type { DocumentDraft } from '@/api/client';
import type { Profile } from '@/api/profile';

export const workTypes = {
  laboratory: 'Лабораторная работа',
  practical: 'Практическая работа',
  coursework: 'Курсовая работа',
};

export function studentName(profile: Profile) {
  const given = [profile.first_name, profile.middle_name].filter(Boolean) as string[];
  const initials = profile.report_settings.name_format === 'initials' && profile.last_name;
  const name = initials ? given.map(part => part[0].toUpperCase() + '.').join(' ') : given.join(' ');
  return [profile.last_name, name].filter(Boolean).join(' ') || profile.display_name || '';
}

export function fillReport(draft: DocumentDraft, profile: Profile | undefined, discipline: string,
  reviewer: string, cover: boolean, number: string): DocumentDraft {
  const prefs = profile?.report_settings;
  return {
    ...draft,
    title_page: {
      ...draft.title_page,
      faculty: profile?.faculty ?? '',
      department: profile?.department ?? '',
      student_group: profile?.student_group ?? '',
      student_name: profile ? studentName(profile) : '',
      discipline: discipline.trim(),
      reviewer_name: reviewer.trim(),
      lab_number: number.trim(),
    },
    settings: {
      ...draft.settings,
      titlePage: cover,
      ...(prefs && {
        pageMargins: prefs.page_margins,
        tableOfContents: prefs.table_of_contents,
        fontFamily: prefs.font_family,
        fontSizePt: prefs.font_size_pt,
        lineSpacing: prefs.line_spacing,
        firstLineIndentCm: prefs.first_line_indent_cm,
        workType: prefs.work_type,
        university: profile?.university ?? '',
        city: profile?.city ?? '',
        course: profile?.course ?? null,
        studyProgram: profile?.study_program ?? '',
      }),
    },
  };
}

export function reportStyle(settings: DocumentDraft['settings']) {
  const font = settings.fontFamily;
  const size = settings.fontSizePt;
  const spacing = settings.lineSpacing;
  const indent = settings.firstLineIndentCm;
  return {
    fontFamily: font === 'Arial' || font === 'Calibri' ? font : 'Times New Roman',
    fontSize: typeof size === 'number' && [10, 12, 14, 16, 18, 20, 24].includes(size) ? size + 'pt' : '14pt',
    lineHeight: typeof spacing === 'number' && spacing >= 1 && spacing <= 3 ? spacing : 1.5,
    '--report-indent': typeof indent === 'number' && indent >= 0 && indent <= 5 ? indent + 'cm' : '1.25cm',
  };
}
